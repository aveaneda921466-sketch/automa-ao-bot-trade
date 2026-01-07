# core/symbol_manager.py

import pandas as pd
import logging
import asyncio
from src.smc.smc_engine import SMCEngine
from src.orderflow.cvd_real import CVDRealTimeEngine
from src.orderflow.orderbook_engine import OrderbookEngine
from src.institutional.etf_flow import ETFFlowEngine
from src.strategy.main_strategy import MainStrategy
from src.regime.market_regime import MarketRegimeDetector
from src.utils.data_loader import DataLoader # Importação adicionada

def _run_analysis_process(config, historical_data, macro_data, cvd_summary, ob_summary):
    """
    Função executada num processo separado para não bloquear o loop de eventos.
    Nota: Esta função não pode ser um método de classe para ser "picklable".
    """
    try:
        # **CORREÇÃO**: O detector de regime é criado e treinado aqui também
        strategy_config = dict(config.items('STRATEGY'))
        regime_detector = MarketRegimeDetector(strategy_config)
        regime_detector.fit(macro_data)

        smc_engine = SMCEngine(historical_data, config)
        smc_summary = smc_engine.get_analysis_summary()

        strategy = MainStrategy(config, regime_detector) # Passa o detector
        current_price = historical_data['close'].iloc[-1]
        timestamp = historical_data.index[-1]

        sinal = strategy.processar_sinal(
            timestamp=timestamp, # Passa o timestamp
            smc_summary=smc_summary,
            cvd_summary=cvd_summary,
            ob_summary=ob_summary,
            current_price=current_price
        )
        return sinal, smc_summary
    except Exception as e:
        logging.error(f"Erro no processo de análise: {e}", exc_info=True)
        return None, None

class SymbolManager:
    def __init__(self, symbol, config, market_data_service, etf_engine, loop, process_executor):
        self.symbol = symbol
        self.config = config
        self.market_data_service = market_data_service
        self.etf_engine = etf_engine
        self.loop = loop
        self.process_executor = process_executor

        # **CORREÇÃO**: Carrega dados e inicializa o detector de regime
        # NOTA: No live trading, idealmente, os dados seriam carregados de uma fonte mais robusta.
        # Para consistência com o backtest, usamos o DataLoader aqui.
        data_path = config.get('DATA', 'FILENAME')
        timeframe = config.get('DATA', 'TIMEFRAME')
        self.data_loader = DataLoader(data_path, timeframe)

        strategy_config = dict(config.items('STRATEGY'))
        self.regime_detector = MarketRegimeDetector(strategy_config)
        self.regime_detector.fit(self.data_loader.macro_data)

        self.strategy = MainStrategy(config, self.regime_detector) # Passa o detector

        self.historical_data = pd.DataFrame()
        self.cvd_engine = CVDRealTimeEngine(symbol, market_data_service.trade_queues.get(symbol), config)
        self.orderbook_engine = OrderbookEngine(symbol)

        self.orderbook_queue = self.market_data_service.orderbook_queues.get(self.symbol)
        self._running = False
        self._orderbook_task = None
        self.last_smc_analysis = None

    def update_historical_data(self, new_data):
        self.historical_data = pd.concat([self.historical_data, new_data]).drop_duplicates().iloc[-5000:]
        self.cvd_engine.ohlcv_data = self.historical_data

    def get_historical_data(self):
        return self.historical_data.copy() if self.historical_data is not None else pd.DataFrame()

    async def _orderbook_consumer_loop(self):
        # ... (lógica existente inalterada)
        pass

    async def processar_analise(self):
        if self.historical_data.empty or len(self.historical_data) < 50:
            return None

        cvd_summary = self.cvd_engine.get_analysis_summary()
        ob_summary = self.orderbook_engine.find_liquidity_walls(self.config.getfloat('ORDERBOOK', 'wall_threshold_usd'))

        # **CORREÇÃO**: Passa os dados macro para o processo
        macro_data = self.data_loader.macro_data

        sinal, smc_summary = await self.loop.run_in_executor(
            self.process_executor,
            _run_analysis_process,
            self.config,
            self.historical_data,
            macro_data, # Passa os dados macro
            cvd_summary,
            ob_summary
        )

        self.last_smc_analysis = smc_summary

        if sinal:
            logging.info(f"SINAL DE {sinal['side']} GERADO PARA {self.symbol}")
            sinal['symbol'] = self.symbol
            return sinal

        return None

    async def start(self):
        # ... (lógica existente inalterada)
        pass

    def stop(self):
        # ... (lógica existente inalterada)
        pass

    def get_latest_smc_analysis(self):
        return self.last_smc_analysis
