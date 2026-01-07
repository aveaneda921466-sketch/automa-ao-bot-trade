# optimizer.py

import optuna
import logging
import warnings
from configparser import ConfigParser
from src.utils.config import load_config
from src.backtest.engine import Backtester

# --- Configuração Inicial ---
# Ignorar avisos de DeprecationWarning que poluem a saída
warnings.filterwarnings("ignore", category=DeprecationWarning)

# Configurar logging para focar nos resultados do Optuna
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
optuna.logging.set_verbosity(optuna.logging.WARNING)

# --- Função Objetivo para o Optuna ---

def objective(trial, config_path, historical_data_path):
    """
    Função que o Optuna irá tentar maximizar.
    Executa um backtest com os parâmetros sugeridos pelo 'trial'.
    """
    cfg = ConfigParser()
    cfg.read(config_path)

    # 1. Sugerir Hiperparâmetros
    # O Optuna irá escolher valores para cada um destes parâmetros em cada 'trial'
    cfg.set('STRATEGY', 'SMC_BIAS_WEIGHT', str(trial.suggest_int('SMC_BIAS_WEIGHT', 0, 100)))
    cfg.set('STRATEGY', 'CVD_DIVERGENCE_WEIGHT', str(trial.suggest_int('CVD_DIVERGENCE_WEIGHT', 0, 100)))
    cfg.set('STRATEGY', 'ETF_FLOW_WEIGHT', str(trial.suggest_int('ETF_FLOW_WEIGHT', 0, 100)))
    cfg.set('STRATEGY', 'LIQUIDITY_WALL_WEIGHT', str(trial.suggest_int('LIQUIDITY_WALL_WEIGHT', 0, 100)))
    cfg.set('STRATEGY', 'MACRO_EVENT_WEIGHT', str(trial.suggest_int('MACRO_EVENT_WEIGHT', 0, 100)))
    cfg.set('STRATEGY', 'SCORE_THRESHOLD', str(trial.suggest_int('SCORE_THRESHOLD', 50, 100))) # Limiar mínimo de 50

    # 2. Executar o Backtest
    try:
        backtester = Backtester(historical_data_path, cfg)
        results = backtester.run()

        # 3. Calcular a Métrica de Risco-Retorno (Calmar Ratio)
        initial_capital = results.get('initial_capital', 0)
        final_capital = results.get('final_capital', 0)
        max_drawdown = results.get('max_drawdown', 0)
        total_trades = results.get('total_trades', 0)

        # --- Lógica de Penalização ---
        # Penaliza fortemente se não houver trades ou se o drawdown for zero (sem risco = sem trades)
        if total_trades < 5 or max_drawdown == 0:
            return -1.0 * (10 - total_trades) # Penaliza mais se houver 0 trades vs 4

        # Calcula o lucro líquido
        net_profit = final_capital - initial_capital

        # Se houver prejuízo, o Calmar Ratio é negativo, o que o Optuna irá evitar
        calmar_ratio = net_profit / max_drawdown if max_drawdown > 0 else -1.0

        return calmar_ratio

    except Exception as e:
        logging.error(f"Erro durante a execução do backtest no trial {trial.number}: {e}", exc_info=True)
        # Retornar um valor muito baixo em caso de erro para que o Optuna descarte estes parâmetros
        return -float('inf')

# --- Ponto de Entrada Principal ---

def main():
    """
    Configura e executa o estudo de otimização do Optuna.
    """
    config_path = 'configs/config-backtest.ini'
    config = load_config(config_path)
    historical_data_path = config.get('DATA', 'FILENAME')

    logging.info("A iniciar o processo de otimização de hiperparâmetros...")

    # Cria um 'estudo' do Optuna. O objetivo é 'maximizar' a função 'objective'.
    study = optuna.create_study(direction='maximize')

    # Inicia a otimização. 'n_trials' é o número de backtests a executar.
    # O 'lambda' é usado para passar argumentos extra para a função 'objective'.
    study.optimize(lambda trial: objective(trial, config_path, historical_data_path), n_trials=200)

    logging.info("Otimização concluída.")

    # Exibe os resultados
    logging.info(f"Melhor Trial: {study.best_trial.number}")
    logging.info(f"Melhor Valor (Calmar Ratio): {study.best_value:.2f}")
    logging.info("Melhores Hiperparâmetros:")
    for key, value in study.best_params.items():
        logging.info(f"  {key}: {value}")

    # Salvar os melhores parâmetros num ficheiro de configuração
    best_config = ConfigParser()
    best_config.read(config_path)
    for key, value in study.best_params.items():
        best_config.set('STRATEGY', key, str(value))

    optimized_config_path = 'configs/config-optimized.ini'
    with open(optimized_config_path, 'w') as configfile:
        best_config.write(configfile)
    logging.info(f"Configuração otimizada guardada em: {optimized_config_path}")


if __name__ == '__main__':
    main()
