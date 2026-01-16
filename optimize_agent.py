# optimize_agent.py

import argparse
import logging
import os
import optuna
import pandas as pd
from functools import partial

from src.drl.train_agent import objective
from src.utils.data_loader import DataLoader
from src.utils.config import load_config

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

def run_optimization(n_trials):
    """
    Executa o processo de otimização de hiperparâmetros com o Optuna.
    """

    # 1. Carregar Configurações e Dados
    config = load_config('configs/config-drl.ini')

    # Construir caminhos absolutos para os ficheiros de dados
    project_root = os.path.abspath(os.path.dirname(__file__))
    train_data_path = os.path.join(project_root, 'BTC_USDT_1m_historical_data_90d.csv')
    eval_data_path = os.path.join(project_root, 'BTC_USDT_1m_evaluation_data.csv')

    # Dados de Treino
    try:
        train_loader = DataLoader(train_data_path, config.get('DATA', 'TIMEFRAME'), config)
        train_df = train_loader.get_data()
    except Exception as e:
        logging.error(f"Erro ao carregar dados de treino: {e}")
        return

    # Dados de Validação/Avaliação
    try:
        eval_loader = DataLoader(eval_data_path, config.get('DATA', 'TIMEFRAME'), config)
        eval_df = eval_loader.get_data()
    except Exception as e:
        logging.error(f"Erro ao carregar dados de avaliação: {e}")
        return

    if train_df is None or eval_df is None:
        logging.error("Falha no carregamento de um dos datasets. A abortar a otimização.")
        return

    # 2. Criar o Estudo Optuna
    # Usamos `partial` para passar os DataFrames para a função `objective`
    objective_func = partial(objective, df=train_df, validation_df=eval_df)

    study = optuna.create_study(direction='maximize')

    # 3. Executar a Otimização
    logging.info(f"A iniciar a otimização com {n_trials} trials...")
    study.optimize(objective_func, n_trials=n_trials)

    # 4. Apresentar os Resultados
    logging.info("Otimização concluída.")
    logging.info(f"Melhor pontuação (Sharpe Ratio): {study.best_value}")
    logging.info("Melhores hiperparâmetros:")
    for key, value in study.best_params.items():
        logging.info(f"  {key}: {value}")

    # Guardar os resultados num ficheiro
    results_df = study.trials_dataframe()
    results_df.to_csv("optuna_results.csv", index=False)
    logging.info("Resultados da otimização guardados em optuna_results.csv")


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument("--n-trials", type=int, default=25, help="Número de trials de otimização a executar.")
    args = parser.parse_args()

    run_optimization(n_trials=args.n_trials)
