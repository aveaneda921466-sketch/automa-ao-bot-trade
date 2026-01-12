# optimizer.py

import optuna
import logging
import warnings
import argparse # <-- 1. Importar argparse
import pandas as pd
from configparser import ConfigParser
from src.utils.config import load_config
from src.backtest.engine import Backtester

# --- Configuração Inicial ---
warnings.filterwarnings("ignore", category=DeprecationWarning)
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
optuna.logging.set_verbosity(optuna.logging.WARNING)

# --- Funções Objetivo Modulares ---

def objective_main(trial, config_path, historical_data_path):
    """Função objetivo para otimizar a MainStrategy (estratégia de tendência)."""
    cfg = ConfigParser()
    cfg.read(config_path)

    # Sugerir hiperparâmetros para a MainStrategy
    cfg.set('STRATEGY', 'SMC_BIAS_WEIGHT', str(trial.suggest_int('SMC_BIAS_WEIGHT', 0, 100)))
    cfg.set('STRATEGY', 'CVD_DIVERGENCE_WEIGHT', str(trial.suggest_int('CVD_DIVERGENCE_WEIGHT', 0, 100)))
    cfg.set('STRATEGY', 'SCORE_THRESHOLD', str(trial.suggest_int('SCORE_THRESHOLD', 50, 100)))

    try:
        backtester = Backtester(historical_data_path, cfg)
        results = backtester.run()

        # Usa o Calmar Ratio como métrica de retorno
        final_capital = results.get('final_capital', 0)
        max_drawdown = results.get('max_drawdown', 0)
        total_trades = results.get('total_trades', 0)

        if total_trades < 5 or max_drawdown == 0:
            return -1.0 * (10 - total_trades)

        net_profit = final_capital - backtester.initial_capital
        calmar_ratio = net_profit / max_drawdown if max_drawdown > 0 else -1.0
        return calmar_ratio

    except Exception as e:
        logging.error(f"Erro no trial (main): {e}", exc_info=True)
        return -float('inf')

def objective_grid(trial, config_path, historical_data_path):
    """Função objetivo para otimizar a GridStrategy."""
    cfg = ConfigParser()
    cfg.read(config_path)

    # Sugerir hiperparâmetros para a GridStrategy
    cfg.set('GRID_STRATEGY', 'GRID_LEVELS', str(trial.suggest_int('GRID_LEVELS', 2, 10)))
    cfg.set('GRID_STRATEGY', 'GRID_RANGE_LOOKBACK', str(trial.suggest_int('GRID_RANGE_LOOKBACK', 12, 72)))
    cfg.set('GRID_STRATEGY', 'GRID_STOP_LOSS_FACTOR', str(trial.suggest_float('GRID_STOP_LOSS_FACTOR', 1.0, 3.0)))

    try:
        backtester = Backtester(historical_data_path, cfg)
        results = backtester.run()

        trades_df = results.get('trades_df')
        if trades_df is None or trades_df.empty:
            return -1.0 # Penaliza se não houver trades

        # Usa a "Caixa Preta" para focar nos trades em regime lateral
        regime_df = pd.read_csv('regime_validation.csv')
        regime_df['Timestamp'] = pd.to_datetime(regime_df['Timestamp'])

        sideways_periods = regime_df[regime_df['Regime'] == 'SIDEWAYS']

        # Filtra os trades que ocorreram durante os períodos laterais
        sideways_trades = trades_df[trades_df['timestamp'].isin(sideways_periods['Timestamp'])]

        if sideways_trades.empty:
            return -1.0

        # A métrica é o lucro líquido total apenas desses trades
        total_profit_sideways = sideways_trades['pnl'].sum()

        return total_profit_sideways

    except Exception as e:
        logging.error(f"Erro no trial (grid): {e}", exc_info=True)
        return -float('inf')

# --- Ponto de Entrada Principal ---

def main():
    """Configura e executa o estudo de otimização para a estratégia escolhida."""
    # 2. Adicionar parser de argumentos
    parser = argparse.ArgumentParser(description="Otimizador de Estratégias de Trading")
    parser.add_argument('--strategy', type=str, required=True, choices=['main', 'grid'],
                        help="A estratégia a ser otimizada ('main' ou 'grid').")
    parser.add_argument('--trials', type=int, default=100,
                        help="O número de trials a executar.")
    args = parser.parse_args()

    config_path = 'configs/config-backtest.ini'
    config = load_config(config_path)
    historical_data_path = config.get('DATA', 'FILENAME')

    logging.info(f"A iniciar otimização para a estratégia: {args.strategy.upper()} com {args.trials} trials...")

    # 3. Lógica de Troca
    if args.strategy == 'main':
        objective_func = objective_main
        target_section = 'STRATEGY'
    elif args.strategy == 'grid':
        objective_func = objective_grid
        target_section = 'GRID_STRATEGY'

    study = optuna.create_study(direction='maximize')
    study.optimize(lambda trial: objective_func(trial, config_path, historical_data_path), n_trials=args.trials)

    logging.info("Otimização concluída.")
    logging.info(f"Melhor Trial: {study.best_trial.number}")
    logging.info(f"Melhor Valor: {study.best_value:.2f}")
    logging.info("Melhores Hiperparâmetros:")
    for key, value in study.best_params.items():
        logging.info(f"  {key}: {value}")

    best_config = ConfigParser()
    best_config.read(config_path)
    for key, value in study.best_params.items():
        best_config.set(target_section, key, str(value))

    optimized_config_path = f'configs/config-optimized-{args.strategy}.ini'
    with open(optimized_config_path, 'w') as configfile:
        best_config.write(configfile)
    logging.info(f"Configuração otimizada guardada em: {optimized_config_path}")

if __name__ == '__main__':
    main()
