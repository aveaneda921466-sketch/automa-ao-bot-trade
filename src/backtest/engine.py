# src/backtest/engine.py

import pandas as pd
import logging
import numpy as np
import matplotlib
matplotlib.use('Agg') # Forçar backend não-interativo
import matplotlib.pyplot as plt

from src.utils.data_loader import DataLoader
from src.regime.market_regime import MarketRegime, MarketRegimeDetector
from src.strategy.main_strategy import MainStrategy
from src.strategy.grid_strategy import GridStrategy # <-- 1. Importar a GridStrategy
from src.smc.smc_engine import SMCEngine
from src.orderflow.cvd_engine import CVDEngine as CVDEngineBacktest
from src.institutional.etf_flow_simulator import ETFFlowSimulator
from src.core.risk_manager import RiskManager

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

class Backtester:
    def __init__(self, historical_data_path, config):
        self.config = config
        self.timeframe = config.get('DATA', 'TIMEFRAME', fallback='1h')
        self.data_loader = DataLoader(historical_data_path, self.timeframe)
        self.aligned_data = self.data_loader.get_data()
        if self.aligned_data is None:
            raise ValueError("Não foi possível carregar ou alinhar os dados históricos.")

        strategy_config = dict(config.items('STRATEGY'))
        self.regime_detector = MarketRegimeDetector(strategy_config)
        self.regime_detector.fit(self.data_loader.macro_data)

        # 2. Inicializar ambas as estratégias
        self.main_strategy = MainStrategy(config, self.regime_detector)
        self.grid_strategy = GridStrategy(config, config.getfloat('TRADING', 'CAPITAL_INICIAL'))

        self.risk_manager = RiskManager(config, state_manager=None)
        self.etf_engine = ETFFlowSimulator(config)

        self.lookback_period = max(300, config.getint('GRID_STRATEGY', 'GRID_RANGE_LOOKBACK', fallback=24))
        if len(self.aligned_data) >= self.lookback_period:
            initial_data = self.aligned_data.iloc[:self.lookback_period]
            self.smc_engine = SMCEngine(initial_data, config)
            self.cvd_engine = CVDEngineBacktest(initial_data, config)
        else:
            self.smc_engine = None
            self.cvd_engine = None

        self.initial_capital = config.getfloat('TRADING', 'CAPITAL_INICIAL')
        self.capital = self.initial_capital
        self.fee_pct = config.getfloat('BACKTEST', 'TAXA_PCT') / 100
        self.slippage_pct = config.getfloat('BACKTEST', 'SLIPPAGE_PCT') / 100

        self.trades = []
        self.equity_curve = []
        self.open_trade = None # Usado pela MainStrategy
        self.peak_capital = self.initial_capital
        self.max_drawdown = 0.0
        self.black_box_log = []

    def run(self):
        # ... (O método run permanece maioritariamente inalterado, a lógica de troca está em _processar_analise_e_trade)
        # A única alteração é que a chamada a _processar_analise_e_trade agora lida com a troca de estratégias.
        logging.info("A iniciar simulação de backtesting com troca de estratégias...")
        report_df = None
        total_trades = 0

        try:
            if len(self.aligned_data) < self.lookback_period or self.smc_engine is None:
                logging.error("Dados históricos insuficientes para o período de lookback.")
                return None

            for i in range(self.lookback_period, len(self.aligned_data)):
                current_candle = self.aligned_data.iloc[i]
                historical_slice = self.aligned_data.iloc[:i+1]

                regime, ema_val, atr_val = self.regime_detector.get_regime(current_candle.name)
                self.black_box_log.append({
                    'Timestamp': current_candle.name, 'Timeframe': self.timeframe,
                    'Close_Price': current_candle['close'], 'Regime': regime.value if regime else 'N/A',
                    'EMA_Value': ema_val, 'ATR_Value': atr_val, 'Sentiment_Score': np.nan
                })

                # A gestão de trades abertos pode precisar de ser unificada se ambas as estratégias puderem ter trades abertos
                # Por agora, assumimos que apenas uma pode estar ativa de cada vez.
                if self.main_strategy_has_open_trade():
                     self._update_open_trade(current_candle)

                # A lógica de processamento agora está dentro da função de troca
                self._processar_com_troca_de_estrategia(current_candle, historical_slice, regime)

                self.equity_curve.append({'timestamp': current_candle.name, 'capital': self.capital})
                self.peak_capital = max(self.peak_capital, self.capital)
                drawdown = (self.peak_capital - self.capital) / self.peak_capital
                self.max_drawdown = max(self.max_drawdown, drawdown)

        finally:
            report_df = self._generate_report()
            if report_df is not None:
                total_trades = len(report_df[report_df['type'] == 'STOP_LOSS']) if 'type' in report_df.columns else 0

        return { 'final_capital': self.capital, 'trades_df': report_df, 'max_drawdown': self.max_drawdown, 'total_trades': total_trades }


    def _processar_com_troca_de_estrategia(self, candle, historical_data, regime):
        """
        Verifica o regime de mercado e aciona a estratégia apropriada.
        """
        if regime == MarketRegime.BULL or regime == MarketRegime.BEAR:
            if self.grid_strategy.active_grid:
                self.grid_strategy.resetar_grelha() # Garante que a grelha é desativada ao sair do regime lateral

            if not self.main_strategy_has_open_trade():
                self._processar_main_strategy(candle)

        elif regime == MarketRegime.SIDEWAYS:
            if self.main_strategy_has_open_trade():
                logging.warning("GRID: A aguardar que o trade da estratégia principal seja fechado antes de iniciar a grelha.")
                return
            self.grid_strategy.process_candle(candle, historical_data)
            self._simular_execucao_grid(candle)


    def _processar_main_strategy(self, current_candle):
        # Esta função contém a lógica que estava anteriormente em _processar_analise_e_trade
        new_candle_df = current_candle.to_frame().T
        self.smc_engine.update(new_candle_df)
        self.cvd_engine.update(new_candle_df)

        smc_summary = self.smc_engine.get_analysis_summary()
        cvd_summary = self.cvd_engine.get_analysis_summary()

        # A MainStrategy já tem o detector de regime e aplica o filtro internamente
        sinal = self.main_strategy.processar_sinal(
            current_candle.name, smc_summary, cvd_summary, None, current_candle['close']
        )

        if sinal:
            # Filtros adicionais como o de ETF podem ser aplicados aqui
            self._executar_trade(sinal['side'], self.smc_engine.data)

    def _simular_execucao_grid(self, candle):
        """
        Lógica de simulação para a GridStrategy. Verifica quais ordens foram "atingidas".
        """
        if not self.grid_strategy.active_grid:
            return

        # Simula o stop-loss do canal
        if candle['high'] > self.grid_strategy.channel_stop_loss['upper'] or candle['low'] < self.grid_strategy.channel_stop_loss['lower']:
            logging.warning(f"GRID_SIM: Stop-loss do canal atingido. Fechando todas as posições.")
            # Aqui iria a lógica para fechar todas as posições abertas da grelha
            self.grid_strategy.resetar_grelha()
            return

        # Simula a execução das ordens
        for line in self.grid_strategy.grid_lines:
            if line['status'] == 'OPEN':
                if line['type'] == 'BUY' and candle['low'] <= line['price']:
                    logging.info(f"GRID_SIM: Ordem de COMPRA executada a {line['price']:.2f}")
                    line['status'] = 'FILLED'
                    # Lógica de TP/SL para esta ordem individual iria aqui
                elif line['type'] == 'SELL' and candle['high'] >= line['price']:
                    logging.info(f"GRID_SIM: Ordem de VENDA executada a {line['price']:.2f}")
                    line['status'] = 'FILLED'
                    # Lógica de TP/SL para esta ordem individual iria aqui

    def main_strategy_has_open_trade(self):
        return self.open_trade is not None

    # As funções _executar_trade, _update_open_trade, e _generate_report permanecem as mesmas
    # por agora, mas _executar_trade e _update_open_trade seriam adaptadas para a GridStrategy
    # numa fase posterior de implementação completa da execução.

    def _executar_trade(self, side, market_data):
        # ... (código existente inalterado)
        pass

    def _update_open_trade(self, candle):
        # ... (código existente inalterado)
        pass

    def _generate_report(self):
        # ... (código existente inalterado)
        pass
