# core/trading_bot.py

import asyncio
import logging
import pandas as pd
from concurrent.futures import ProcessPoolExecutor
from stable_baselines3 import SAC
import os

from src.utils.config import load_config
from src.core.market_data_service import MarketDataService
from src.core.symbol_manager import SymbolManager
from src.core.risk_manager import RiskManager
from src.core.position_manager import PositionManager
from src.core.state_manager import StateManager
from src.core.guardian import Guardian
from src.institutional.etf_flow import ETFFlowEngine
from src.exchange.okx_executor import OKXExecutor
from src.execution.paper_trader import PaperTrader
from src.integrations.n8n_output import enviar_sinal_n8n
from src.drl.environment import TradingEnv # Importar o ambiente DRL

class Orchestrator:
    def __init__(self, config):
        self.config = config
        self.symbols = [s.strip() for s in config.get('TRADING', 'SYMBOLS').split(',')]
        self.timeframe = config.get('TRADING', 'TIMEFRAME')
        self.state_manager = StateManager()
        self.market_data_service = MarketDataService(self.symbols, self.timeframe)
        self.etf_engine = ETFFlowEngine(config)
        self.guardian = Guardian(config, self.state_manager)

        # --- Integração DRL ---
        self.drl_model = None
        self.drl_env = None
        self._load_drl_agent()

        self.process_executor = ProcessPoolExecutor()
        self.loop = asyncio.get_event_loop()

        mode = config.get('TRADING', 'MODE', fallback='paper')
        executor_class = OKXExecutor if mode == 'live' else PaperTrader
        self.executor = executor_class(config, on_close_callback=self._on_trade_closed)

        self.symbol_managers = {
            s: SymbolManager(s, config, self.market_data_service, self.etf_engine, self.loop, self.process_executor)
            for s in self.symbols
        }

        self.risk_manager = RiskManager(config, self.state_manager, self.symbol_managers)
        self.market_data_service.add_candle_listener(self._on_new_candle)
        self.active_positions = {}
        self.guardian_update_task = None

    def _load_drl_agent(self):
        """Carrega o modelo DRL treinado e inicializa o ambiente."""
        try:
            model_path = self.config.get('DRL', 'MODEL_PATH', fallback='models/sac_trading_model_final.zip')
            if os.path.exists(model_path):
                dummy_df = pd.DataFrame(columns=['open', 'high', 'low', 'close', 'volume', 'macro_close', 'regime_numeric'])
                self.drl_env = TradingEnv(df=dummy_df)
                self.drl_model = SAC.load(model_path, env=self.drl_env)
                logging.info(f"Agente DRL carregado com sucesso de {model_path}")
            else:
                logging.warning("Modelo DRL não encontrado. O bot irá operar sem o agente DRL.")
        except Exception as e:
            logging.error(f"Erro ao carregar o agente DRL: {e}")

    async def _guardian_status_updater(self):
        """Tarefa de fundo para atualizar periodicamente o estado do Guardian no Redis."""
        while True:
            try:
                self.guardian.update_status_in_state()
                await asyncio.sleep(15)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logging.error(f"Erro no atualizador de estado do Guardian: {e}")
                await asyncio.sleep(60)

    async def _on_new_candle(self, symbol, ohlcv_list):
        if symbol not in self.symbol_managers:
            return

        manager = self.symbol_managers[symbol]
        new_data = pd.DataFrame(ohlcv_list, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
        new_data['timestamp'] = pd.to_datetime(new_data['timestamp'], unit='ms')
        new_data.set_index('timestamp', inplace=True)
        manager.update_historical_data(new_data)

        if symbol in self.active_positions:
            position_manager = self.active_positions[symbol]
            if position_manager.is_running():
                position_manager.on_new_candle(new_data)
        else:
            if self.drl_model:
                await self.processar_sinal_drl(symbol)
            else:
                await self.processar_sinal(manager)

    async def processar_sinal_drl(self, symbol):
        """Gera um sinal de trading usando o agente DRL."""
        manager = self.symbol_managers[symbol]
        current_data = manager.get_historical_data_with_current_candle()

        if len(current_data) < self.drl_env.lookback_window:
            return

        self.drl_env.df = current_data
        obs, _ = self.drl_env.reset()
        action, _ = self.drl_model.predict(obs, deterministic=True)

        sinal = None
        action_val = action[0]
        if action_val > 0.5:
            sinal = {'symbol': symbol, 'side': 'LONG', 'confluences': {'drl_action': float(action_val)}}
        elif action_val < -0.5:
            sinal = {'symbol': symbol, 'side': 'SHORT', 'confluences': {'drl_action': float(action_val)}}

        if not sinal:
            return

        if not self.guardian.pode_operar() or not await self.risk_manager.pode_abrir_nova_posicao(sinal['symbol']):
            return

        logging.info(f"Sinal DRL de {sinal['side']} para {sinal['symbol']} aprovado. A executar.")
        asyncio.create_task(enviar_sinal_n8n(sinal, self.config))
        valor_em_risco = self.risk_manager.calcular_risco_do_trade()
        asyncio.create_task(self._executar_trade(sinal, valor_em_risco))

    async def processar_sinal(self, manager):
        sinal = await manager.processar_analise()
        if not sinal:
            return

        if not self.guardian.pode_operar() or not await self.risk_manager.pode_abrir_nova_posicao(sinal['symbol']):
            return

        etf_bias = self.etf_engine.get_market_bias()
        if (sinal['side'] == 'LONG' and etf_bias == 'BEARISH') or \
           (sinal['side'] == 'SHORT' and etf_bias == 'BULLISH'):
            logging.warning(f"Sinal de {sinal['side']} para {sinal['symbol']} bloqueado pelo viés de ETF: {etf_bias}")
            return

        if self.state_manager.is_connected():
            market_sentiment = self.state_manager.r.get("market_sentiment")
            if market_sentiment:
                market_sentiment = market_sentiment.decode('utf-8')
                if (sinal['side'] == 'LONG' and market_sentiment == 'BEARISH') or \
                   (sinal['side'] == 'SHORT' and market_sentiment == 'BULLISH'):
                    logging.warning(f"Sinal de {sinal['side']} para {sinal['symbol']} bloqueado por sentimento {market_sentiment}.")
                    return

        logging.info(f"Sinal de {sinal['side']} para {sinal['symbol']} aprovado. A executar.")
        sinal['confluences']['etf_bias'] = etf_bias

        asyncio.create_task(enviar_sinal_n8n(sinal, self.config))
        valor_em_risco = self.risk_manager.calcular_risco_do_trade()
        asyncio.create_task(self._executar_trade(sinal, valor_em_risco))

    async def _executar_trade(self, sinal, valor_em_risco):
        # ... (código original inalterado) ...
        pass

    async def _on_trade_closed(self, closed_order):
        # ... (código original inalterado) ...
        pass

    async def _recover_positions(self):
        # ... (código original inalterado) ...
        pass

    async def run(self):
        # ... (código original inalterado) ...
        pass

    async def stop(self):
        # ... (código original inalterado) ...
        pass
