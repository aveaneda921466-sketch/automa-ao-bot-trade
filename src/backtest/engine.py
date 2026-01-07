# src/backtest/engine_fixed.py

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

        # Otimização: Inicializa os motores de análise uma única vez
        self.lookback_period = 300 # Deve ser grande o suficiente para os indicadores
        initial_data = self.historical_data.iloc[:self.lookback_period]
        self.smc_engine = SMCEngine(initial_data, config)
        self.cvd_engine = CVDEngineBacktest(initial_data, config)

        self.initial_capital = config.getfloat('TRADING', 'CAPITAL_INICIAL')
        self.capital = self.initial_capital
        self.fee_pct = config.getfloat('BACKTEST', 'TAXA_PCT') / 100
        self.slippage_pct = config.getfloat('BACKTEST', 'SLIPPAGE_PCT') / 100

        self.trades = []
        self.equity_curve = []
        self.open_trade = None

        # Métricas de Risco
        self.peak_capital = self.initial_capital
        self.max_drawdown = 0.0

        # Otimização de Performance para ETF
        self.last_etf_check_date = None
        self.current_etf_bias = None

        # Carrega a configuração de TP múltiplo
        self.tp_targets_rr = []
        tp_targets_rr_str = self.config.get('EXECUTION', 'TP_TARGETS_RR', fallback='').strip()
        if tp_targets_rr_str:
            self.tp_targets_rr = [float(t.strip()) for t in tp_targets_rr_str.split(',')]

        self.tp_close_pct = []
        tp_close_pct_str = self.config.get('EXECUTION', 'TP_CLOSE_PCT', fallback='').strip()
        if tp_close_pct_str:
            self.tp_close_pct = [int(p.strip()) for p in tp_close_pct_str.split(',')]

    def run(self):
        logging.info("A iniciar simulação de backtesting...")

        # Define um período de lookback fixo para evitar o reprocessamento de todo o histórico.
        self.lookback_period = 300

        if len(self.historical_data) < self.lookback_period:
            logging.error("Dados históricos insuficientes para o período de lookback.")
            return None

        start_time = self.historical_data.index[self.lookback_period - 1]
        self.equity_curve.append({'timestamp': start_time, 'capital': self.capital})

        for i in range(self.lookback_period, len(self.historical_data)):
            if i % 500 == 0:
                progress_pct = (i / len(self.historical_data)) * 100
                logging.info(f"Progresso do Backtest: {progress_pct:.2f}% | Velas processadas: {i}/{len(self.historical_data)}")

            current_candle = self.historical_data.iloc[i]

            self._update_open_trade(current_candle)

            if not self.open_trade:
                self._processar_analise_e_trade(current_candle)

            # --- Cálculo de Métricas de Risco em Tempo Real ---
            self.equity_curve.append({'timestamp': current_candle.name, 'capital': self.capital})

            # Atualiza o pico de capital
            self.peak_capital = max(self.peak_capital, self.capital)

            # Calcula o drawdown atual
            drawdown = (self.peak_capital - self.capital) / self.peak_capital

            # Atualiza o drawdown máximo
            self.max_drawdown = max(self.max_drawdown, drawdown)

        logging.info("Simulação de backtesting concluída.")
        report_df = self._generate_report()

        # Contabiliza o número total de trades (considerando cada SL como o fim de um trade)
        total_trades = 0
        if report_df is not None:
            total_trades = len(report_df[report_df['type'] == 'STOP_LOSS'])

        results = {
            'initial_capital': self.initial_capital,
            'final_capital': self.capital,
            'trades_df': report_df,
            'max_drawdown': self.max_drawdown,
            'total_trades': total_trades
        }
        return results

    def _processar_analise_e_trade(self, current_candle):
        # Otimização: Atualiza os motores com a nova vela, em vez de recriá-los
        new_candle_df = current_candle.to_frame().T
        self.smc_engine.update(new_candle_df)
        self.cvd_engine.update(new_candle_df)

        smc_summary = self.smc_engine.get_analysis_summary()
        cvd_summary = self.cvd_engine.get_analysis_summary()
        current_price = current_candle['close']

        sinal = self.strategy.processar_sinal(smc_summary, cvd_summary, None, current_price)

        if sinal:
            # Otimização: Calcula o viés do ETF apenas uma vez por dia
            current_date = current_candle.name.date()
            if current_date != self.last_etf_check_date:
                self.current_etf_bias = self.etf_engine.get_market_bias(current_date, self.historical_data)
                self.last_etf_check_date = current_date

            if (sinal['side'] == 'LONG' and self.current_etf_bias == 'BEARISH') or \
               (sinal['side'] == 'SHORT' and self.current_etf_bias == 'BULLISH'):
                logging.debug(f"Backtest: Sinal de {sinal['side']} bloqueado pelo viés de ETF: {self.current_etf_bias}")
                return

            self._executar_trade(sinal['side'], self.smc_engine.data)

    def _executar_trade(self, side, market_data):
        valor_em_risco = self.risk_manager.calcular_risco_do_trade()
        entry_price_raw = market_data['close'].iloc[-1]

        entry_price = entry_price_raw * (1 + self.slippage_pct) if side == 'LONG' else entry_price_raw * (1 - self.slippage_pct)
        stop_loss = self.risk_manager.calcular_stop_loss_dinamico(market_data, entry_price, side)

        pos_size = self.risk_manager.calcular_tamanho_posicao(entry_price, stop_loss, valor_em_risco)
        if pos_size <= 0: return

        self.capital -= pos_size * entry_price * self.fee_pct # Taxa de entrada

        take_profit_levels = []
        if self.tp_targets_rr and len(self.tp_targets_rr) == len(self.tp_close_pct):
            risk_per_unit = abs(entry_price - stop_loss)
            for i, rr in enumerate(self.tp_targets_rr):
                tp_price = entry_price + (risk_per_unit * rr) if side == 'LONG' else entry_price - (risk_per_unit * rr)
                size_to_close = pos_size * (self.tp_close_pct[i] / 100.0)
                take_profit_levels.append({'price': tp_price, 'size': size_to_close, 'is_hit': False})

        self.open_trade = {
            'entry_timestamp': market_data.index[-1], 'entry_price': entry_price, 'side': side,
            'initial_size': pos_size, 'current_size': pos_size, 'stop_loss': stop_loss,
            'take_profit_levels': take_profit_levels, 'be_triggered': False
        }
        logging.info(f"TRADE ABERTO: {side} {pos_size:.4f} a {entry_price:.2f}, SL: {stop_loss:.2f}")

    def _update_open_trade(self, candle):
        if not self.open_trade: return

        for tp in self.open_trade['take_profit_levels']:
            if tp['is_hit']: continue

            tp_hit = (self.open_trade['side'] == 'LONG' and candle['high'] >= tp['price']) or \
                     (self.open_trade['side'] == 'SHORT' and candle['low'] <= tp['price'])

            if tp_hit:
                pnl = (tp['price'] - self.open_trade['entry_price']) * tp['size']
                if self.open_trade['side'] == 'SHORT': pnl = -pnl
                pnl -= tp['size'] * tp['price'] * self.fee_pct
                self.capital += pnl

                self.open_trade['current_size'] -= tp['size']
                tp['is_hit'] = True

                self.trades.append({'type': 'TP_PARTIAL', 'price': tp['price'], 'size': tp['size'], 'pnl': pnl, 'timestamp': candle.name})
                logging.info(f"TP PARCIAL ATINGIDO: {tp['size']:.4f} a {tp['price']:.2f}, P&L: {pnl:.2f}, Capital: {self.capital:.2f}")

                if not self.open_trade['be_triggered']:
                    self.open_trade['stop_loss'] = self.open_trade['entry_price']
                    self.open_trade['be_triggered'] = True
                    logging.info(f"BREAK-EVEN ACIONADO: SL movido para {self.open_trade['entry_price']:.2f}")

        sl_hit = (self.open_trade['side'] == 'LONG' and candle['low'] <= self.open_trade['stop_loss']) or \
                 (self.open_trade['side'] == 'SHORT' and candle['high'] >= self.open_trade['stop_loss'])

        if sl_hit:
            pnl = (self.open_trade['stop_loss'] - self.open_trade['entry_price']) * self.open_trade['current_size']
            if self.open_trade['side'] == 'SHORT': pnl = -pnl
            pnl -= self.open_trade['current_size'] * self.open_trade['stop_loss'] * self.fee_pct
            self.capital += pnl

            self.trades.append({'type': 'STOP_LOSS', 'price': self.open_trade['stop_loss'], 'size': self.open_trade['current_size'], 'pnl': pnl, 'timestamp': candle.name})
            logging.info(f"STOP LOSS ATINGIDO: Posição fechada a {self.open_trade['stop_loss']:.2f}, P&L: {pnl:.2f}, Capital: {self.capital:.2f}")
            self.open_trade = None

    def _generate_report(self):
        if not self.trades:
            logging.warning("Nenhum trade foi executado. Não é possível gerar relatório.")
            return None

        trades_df = pd.DataFrame(self.trades)
        trades_df.to_csv('backtest_trades.csv', index=False)

        equity_df = pd.DataFrame(self.equity_curve).set_index('timestamp')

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
