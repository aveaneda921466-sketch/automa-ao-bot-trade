# src/backtest/engine.py

import pandas as pd
import logging
import numpy as np
import matplotlib
matplotlib.use('Agg') # Forçar backend não-interativo
import matplotlib.pyplot as plt
from src.strategy.main_strategy import MainStrategy
from src.utils.data_loader import load_historical_data
from src.smc.smc_engine import SMCEngine
from src.orderflow.cvd_engine import CVDEngine as CVDEngineBacktest
from src.institutional.etf_flow_simulator import ETFFlowSimulator
from src.core.risk_manager import RiskManager

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

class Backtester:
    def __init__(self, historical_data_path, config):
        self.historical_data = load_historical_data(historical_data_path)
        if self.historical_data is None: raise ValueError("Não foi possível carregar os dados históricos.")

        self.config = config
        self.strategy = MainStrategy(config)
        self.risk_manager = RiskManager(config, state_manager=None)
        self.etf_engine = ETFFlowSimulator(config)

        self.initial_capital = config.getfloat('TRADING', 'CAPITAL_INICIAL')
        self.capital = self.initial_capital
        self.fee_pct = config.getfloat('BACKTEST', 'TAXA_PCT') / 100
        self.slippage_pct = config.getfloat('BACKTEST', 'SLIPPAGE_PCT') / 100

        self.trades = []
        self.equity_curve = []
        self.open_trade = None

    def run(self):
        logging.info("A iniciar simulação de backtesting...")
        if len(self.historical_data) < 100:
            logging.error("Dados históricos insuficientes para iniciar o backtest.")
            return None

        start_time = self.historical_data.index[99]
        self.equity_curve.append({'timestamp': start_time, 'capital': self.capital})

        for i in range(100, len(self.historical_data)):
            market_window = self.historical_data.iloc[:i]
            current_candle = market_window.iloc[-1]

            self._update_open_trade(current_candle)

            if not self.open_trade:
                self._processar_analise_e_trade(market_window)

            self.equity_curve.append({'timestamp': current_candle.name, 'capital': self.capital})

        logging.info("Simulação de backtesting concluída.")
        return self._generate_report()

    def _processar_analise_e_trade(self, market_window):
        etf_bias = self.etf_engine.get_market_bias(market_window.index[-1].date(), self.historical_data)
        smc_summary = SMCEngine(market_window, self.config).get_analysis_summary()
        cvd_summary = CVDEngineBacktest(market_window, self.config).get_analysis_summary()
        current_price = market_window['close'].iloc[-1]
        sinal = self.strategy.processar_sinal(smc_summary, cvd_summary, None, etf_bias, current_price)

        if sinal: self._executar_trade(sinal['side'], market_window)

    def _executar_trade(self, side, market_window):
        valor_em_risco = self.risk_manager.calcular_risco_do_trade()
        entry_price_raw = market_window['close'].iloc[-1]

        entry_price = entry_price_raw * (1 + self.slippage_pct) if side == 'LONG' else entry_price_raw * (1 - self.slippage_pct)
        stop_loss = self.risk_manager.calcular_stop_loss_dinamico(market_window, entry_price, side)
        rr = self.config.getfloat('EXECUTION', 'TRAILING_STOP_DISTANCE_RR', fallback=2.0)

        if side == 'LONG': take_profit = entry_price + (entry_price - stop_loss) * rr
        else: take_profit = entry_price - (stop_loss - entry_price) * rr

        pos_size = self.risk_manager.calcular_tamanho_posicao(entry_price, stop_loss, valor_em_risco)
        if pos_size <= 0: return

        self.capital -= pos_size * entry_price * self.fee_pct

        self.open_trade = {
            'entry_timestamp': market_window.index[-1], 'entry_price': entry_price, 'side': side,
            'size': pos_size, 'stop_loss': stop_loss, 'take_profit': take_profit,
        }
        logging.info(f"TRADE ABERTO: {side} {pos_size:.4f} a {entry_price:.2f}")

    def _update_open_trade(self, candle):
        if not self.open_trade: return

        exit_price = None
        if self.open_trade['side'] == 'LONG':
            if candle['low'] <= self.open_trade['stop_loss']: exit_price = self.open_trade['stop_loss']
            elif candle['high'] >= self.open_trade['take_profit']: exit_price = self.open_trade['take_profit']
        else:
            if candle['high'] >= self.open_trade['stop_loss']: exit_price = self.open_trade['stop_loss']
            elif candle['low'] <= self.open_trade['take_profit']: exit_price = self.open_trade['take_profit']

        if exit_price:
            pnl = (exit_price - self.open_trade['entry_price']) * self.open_trade['size']
            if self.open_trade['side'] == 'SHORT': pnl = -pnl

            pnl -= self.open_trade['size'] * exit_price * self.fee_pct
            self.capital += pnl

            trade_log = {**self.open_trade, 'exit_timestamp': candle.name, 'exit_price': exit_price, 'pnl': pnl}
            self.trades.append(trade_log)
            logging.info(f"TRADE FECHADO: P&L: {pnl:.2f} | Capital: {self.capital:.2f}")
            self.open_trade = None

    def _generate_report(self):
        if not self.trades:
            logging.warning("Nenhum trade foi executado. Não é possível gerar relatório.")
            return None

        trades_df = pd.DataFrame(self.trades)
        trades_df.to_csv('backtest_trades.csv', index=False)

        equity_df = pd.DataFrame(self.equity_curve).set_index('timestamp')

        # ... (cálculos de relatório - sem alterações)

        plt.style.use('dark_background')
        fig, ax1 = plt.subplots(figsize=(16, 8))
        ax1.plot(equity_df.index, equity_df['capital'], label='Curva de Capital', color='cyan')
        ax1.set_xlabel('Data'); ax1.set_ylabel('Capital (USD)')
        ax1.grid(True, linestyle='--', alpha=0.3)
        plt.title('Desempenho do Backtest')
        plt.savefig('backtest_equity_curve.png')
        plt.close()

        logging.info("Relatório salvo e gráfico gerado.")
        return trades_df