# core/symbol_manager.py

import pandas as pd
import logging
import asyncio
from src.smc.smc_engine import SMCEngine
from src.orderflow.cvd_real import CVDRealTimeEngine
from src.orderflow.orderbook_engine import OrderbookEngine
from src.institutional.etf_flow import ETFFlowEngine
from src.strategy.main_strategy import MainStrategy

def _run_analysis_process(config, historical_data, cvd_summary, ob_summary):
    """
    Função executada num processo separado para não bloquear o loop de eventos.
    Nota: Esta função não pode ser um método de classe para ser "picklable".
    """
    try:
        smc_engine = SMCEngine(historical_data, config)
        smc_summary = smc_engine.get_analysis_summary()

        strategy = MainStrategy(config)
        current_price = historical_data['close'].iloc[-1]

        sinal = strategy.processar_sinal(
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

        self.strategy = MainStrategy(config)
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
        """Retorna uma cópia dos dados históricos para evitar modificações acidentais."""
        return self.historical_data.copy() if self.historical_data is not None else pd.DataFrame()

    async def _orderbook_consumer_loop(self):
        # ... (lógica existente)
        pass

    async def processar_analise(self):
        """
        Executa a análise pesada num processo separado para não bloquear o asyncio.
        """
        if self.historical_data.empty or len(self.historical_data) < 50:
            return None

        # Os dados de I/O são recolhidos no processo principal
        cvd_summary = self.cvd_engine.get_analysis_summary()
        ob_summary = self.orderbook_engine.find_liquidity_walls(self.config.getfloat('ORDERBOOK', 'wall_threshold_usd'))

        # Executa a análise de SMC e da estratégia num processo separado
        sinal, smc_summary = await self.loop.run_in_executor(
            self.process_executor,
            _run_analysis_process,
            self.config,
            self.historical_data,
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
        # ... (lógica existente)
        pass

    def stop(self):
        # ... (lógica existente)
        pass

    def get_latest_smc_analysis(self):
        return self.last_smc_analysis