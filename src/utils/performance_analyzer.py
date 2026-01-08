# src/utils/performance_analyzer.py

import pandas as pd
import logging
import argparse

class PerformanceAnalyzer:
    """
    Analisa os resultados de um backtest para fornecer um relatório de desempenho
    segmentado por regime de mercado (BULL, BEAR, SIDEWAYS).
    """
    def __init__(self, trades_filepath, regime_filepath):
        self.trades_filepath = trades_filepath
        self.regime_filepath = regime_filepath
        self.trades_df = None
        self.regime_df = None

    def load_data(self):
        try:
            self.trades_df = pd.read_csv(self.trades_filepath)
            self.regime_df = pd.read_csv(self.regime_filepath)

            self.trades_df['timestamp'] = pd.to_datetime(self.trades_df['timestamp'])
            self.regime_df['Timestamp'] = pd.to_datetime(self.regime_df['Timestamp'])

            logging.info("Ficheiros de trades e de regime carregados com sucesso.")
            return True
        except FileNotFoundError as e:
            logging.error(f"Erro ao carregar os dados: {e}.")
            return False

    def analyze(self):
        if not self.load_data():
            return

        if self.trades_df.empty:
            logging.warning("O ficheiro de trades está vazio. Não há desempenho para analisar.")
            # Mesmo sem trades, imprime um relatório vazio para consistência
            print("\n--- Relatório de Desempenho por Regime de Mercado ---")
            for regime in ['BULL', 'BEAR', 'SIDEWAYS']:
                print(f"\n===== Regime: {regime} =====")
                print("Nenhum trade executado neste regime.")
            print("\n-----------------------------------------------------\n")
            return

        merged_df = pd.merge_asof(
            self.trades_df.sort_values('timestamp'),
            self.regime_df.sort_values('Timestamp').rename(columns={'Timestamp': 'timestamp', 'Regime': 'regime'}),
            on='timestamp',
            direction='nearest'
        )

        print("\n--- Relatório de Desempenho por Regime de Mercado ---")

        for regime in ['BULL', 'BEAR', 'SIDEWAYS']:
            regime_trades = merged_df[merged_df['regime'] == regime]

            print(f"\n===== Regime: {regime} =====")

            if regime_trades.empty:
                print("Nenhum trade executado neste regime.")
                continue

            total_trades = len(regime_trades)
            lucro_total = regime_trades['pnl'].sum()

            wins = regime_trades[regime_trades['pnl'] > 0]
            losses = regime_trades[regime_trades['pnl'] <= 0]

            num_wins = len(wins)
            taxa_acerto = (num_wins / total_trades) * 100 if total_trades > 0 else 0

            media_lucro = wins['pnl'].mean() if num_wins > 0 else 0
            media_prejuizo = losses['pnl'].mean() if len(losses) > 0 else 0

            payoff_ratio = abs(media_lucro / media_prejuizo) if media_prejuizo != 0 else float('inf')

            print(f"Trades Totais: {total_trades}")
            print(f"Lucro/Prejuízo Total: {lucro_total:,.2f} USD")
            print(f"Taxa de Acerto: {taxa_acerto:.2f}%")
            print(f"Payoff Ratio: {payoff_ratio:.2f}")

        print("\n-----------------------------------------------------\n")


def main():
    parser = argparse.ArgumentParser(description="Analisador de Desempenho de Backtest por Regime")
    parser.add_argument('--trades', type=str, default='backtest_trades.csv', help="Caminho para o ficheiro de trades.")
    parser.add_argument('--regime', type=str, default='regime_validation.csv', help="Caminho para o ficheiro de validação de regime.")
    args = parser.parse_args()

    analyzer = PerformanceAnalyzer(trades_filepath=args.trades, regime_filepath=args.regime)
    analyzer.analyze()

if __name__ == '__main__':
    main()
