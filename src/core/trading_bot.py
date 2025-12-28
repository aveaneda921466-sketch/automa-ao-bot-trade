# core/trading_bot.py

import asyncio
import logging
import pandas as pd
from concurrent.futures import ProcessPoolExecutor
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

class Orchestrator:
    def __init__(self, config):
        self.config = config
        self.symbols = [s.strip() for s in config.get('TRADING', 'SYMBOLS').split(',')]
        self.timeframe = config.get('TRADING', 'TIMEFRAME')
        self.state_manager = StateManager()
        self.market_data_service = MarketDataService(self.symbols, self.timeframe)
        self.market_data_service.add_candle_listener(self._on_new_candle)
        self.risk_manager = RiskManager(config, self.state_manager)
        self.etf_engine = ETFFlowEngine(config)
        self.guardian = Guardian(config, self.state_manager)

        # Pool de processos para cálculos pesados
        self.process_executor = ProcessPoolExecutor()
        self.loop = asyncio.get_event_loop()

        mode = config.get('TRADING', 'MODE', fallback='paper')
        executor_class = OKXExecutor if mode == 'live' else PaperTrader
        self.executor = executor_class(config, on_close_callback=self._on_trade_closed)

        # Passa as dependências, incluindo o executor de processos
        self.symbol_managers = {
            s: SymbolManager(s, config, self.market_data_service, self.etf_engine, self.loop, self.process_executor)
            for s in self.symbols
        }
        self.active_positions = {}
        self.guardian_update_task = None

    async def _guardian_status_updater(self):
        """Tarefa de fundo para atualizar periodicamente o estado do Guardian no Redis."""
        while True:
            try:
                self.guardian.update_status_in_state()
                await asyncio.sleep(15) # Atualiza a cada 15 segundos
            except asyncio.CancelledError:
                break
            except Exception as e:
                logging.error(f"Erro no atualizador de estado do Guardian: {e}")
                await asyncio.sleep(60)

    async def _on_new_candle(self, symbol, ohlcv_list):
        if symbol in self.symbol_managers:
            manager = self.symbol_managers[symbol]
            new_data = pd.DataFrame(ohlcv_list, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
            new_data['timestamp'] = pd.to_datetime(new_data['timestamp'], unit='ms')
            new_data.set_index('timestamp', inplace=True)
            manager.update_historical_data(new_data)

            if symbol not in self.active_positions:
                await self.processar_sinal(manager)

    async def processar_sinal(self, manager):
        # --- Camadas de Segurança Globais ---
        if not self.guardian.pode_operar():
            # O Guardian já loga o motivo, então não precisamos logar aqui.
            return

        if not await self.risk_manager.pode_abrir_nova_posicao():
            # O RiskManager também já loga o motivo.
            return

        sinal = await manager.processar_analise()
        if sinal:
            # --- Camada de Filtro Macro ---
            etf_bias = self.etf_engine.get_market_bias()
            if (sinal['side'] == 'LONG' and etf_bias == 'BEARISH') or \
               (sinal['side'] == 'SHORT' and etf_bias == 'BULLISH'):
                logging.warning(f"Sinal de {sinal['side']} para {sinal['symbol']} bloqueado pelo viés de ETF: {etf_bias}")
                return

            # --- Camada de Filtro de Sentimento (Manual/API) ---
            if self.state_manager.is_connected():
                market_sentiment = self.state_manager.r.get("market_sentiment")
                if market_sentiment:
                    market_sentiment = market_sentiment.decode('utf-8')
                    if sinal['side'] == 'LONG' and market_sentiment == 'BEARISH':
                        logging.warning(f"Sinal de LONG para {sinal['symbol']} bloqueado por sentimento BEARISH.")
                        return
                    if sinal['side'] == 'SHORT' and market_sentiment == 'BULLISH':
                        logging.warning(f"Sinal de SHORT para {sinal['symbol']} bloqueado por sentimento BULLISH.")
                        return

            logging.info(f"Sinal de {sinal['side']} para {sinal['symbol']} aprovado por todos os filtros. A executar.")

            # Adiciona o etf_bias ao payload para fins de log e N8N
            sinal['confluences']['etf_bias'] = etf_bias

            # --- Envio para N8N ---
            asyncio.create_task(enviar_sinal_n8n(sinal, self.config))

            # --- Execução do Trade ---
            valor_em_risco = self.risk_manager.calcular_risco_do_trade()
            asyncio.create_task(self._executar_trade(sinal, valor_em_risco))

    async def _executar_trade(self, sinal, valor_em_risco):
        symbol, side = sinal['symbol'], sinal['side']
        entry_price = self.symbol_managers[symbol].historical_data['close'].iloc[-1]
        stop_loss = self.risk_manager.calcular_stop_loss_dinamico(self.symbol_managers[symbol].historical_data, entry_price, side)
        pos_size = self.risk_manager.calcular_tamanho_posicao(entry_price, stop_loss, valor_em_risco)
        if pos_size <= 0: return

        order = await self.executor.criar_ordem_mercado(symbol, 'buy' if side == 'LONG' else 'sell', pos_size)
        if not order: return

        sl_order = await self.executor.place_stop_loss(symbol, 'buy' if side == 'LONG' else 'sell', pos_size, stop_loss)
        if not sl_order:
            logging.error(f"Não foi possível colocar SL para {symbol}. A fechar a posição.")
            return

        trade_data = {**order, 'side': side, 'stop_loss_order': sl_order}
        if self.state_manager.is_connected():
            self.state_manager.save_position(symbol, trade_data)

        position_manager = PositionManager(trade_data, self.symbol_managers[symbol], self.executor, self.config)
        await position_manager.start()

        self.active_positions[symbol] = position_manager
        self.risk_manager.registrar_novo_trade(symbol, valor_em_risco)

    async def _on_trade_closed(self, symbol, pnl):
        if symbol in self.active_positions:
            position_manager = self.active_positions.pop(symbol)
            position_manager.stop()

            if self.state_manager.is_connected():
                self.state_manager.delete_position(symbol)
                self.risk_manager.update_daily_pnl(pnl)

            # Informa o Guardian sobre o resultado do trade
            self.guardian.record_trade(pnl)

            self.risk_manager.remover_trade_fechado(symbol)
            logging.info(f"Posição para {symbol} fechada com P&L de {pnl:.2f}.")

    async def _recover_positions(self):
        if not self.state_manager.is_connected():
            return
        recovered_positions = self.state_manager.get_all_positions()
        for trade_data in recovered_positions:
            symbol = trade_data['symbol']
            position_manager = PositionManager(trade_data, self.symbol_managers[symbol], self.executor, self.config)
            await position_manager.start()
            self.active_positions[symbol] = position_manager
            self.risk_manager.registrar_novo_trade(symbol, 0)

    async def run(self):
        if hasattr(self.executor, 'start'):
            await self.executor.start()
        await self.market_data_service.start()
        for sm in self.symbol_managers.values():
            await sm.start()
        await self._recover_positions()

        # Inicia a tarefa de fundo do Guardian
        self.guardian_update_task = asyncio.create_task(self._guardian_status_updater())

        logging.info(f"--- ORQUESTRADOR INICIADO ---")

    async def stop(self):
        logging.info("--- A DESLIGAR O ORQUESTRADOR ---")

        # Para a tarefa de fundo do Guardian
        if self.guardian_update_task:
            self.guardian_update_task.cancel()
            await asyncio.sleep(0.1) # Permite que o cancelamento seja processado

        for pm in self.active_positions.values():
            pm.stop()
        for sm in self.symbol_managers.values():
            sm.stop()
        await self.market_data_service.stop()
        await self.executor.fechar_conexao()

        self.process_executor.shutdown(wait=True)
        logging.info("--- ORQUESTRADOR DESLIGADO ---")