# data/loader.py

import pandas as pd
import logging
import os

def load_historical_data(file_path):
    """
    Carrega os dados históricos de um ficheiro CSV.
    """
    if not os.path.exists(file_path):
        logging.error(f"O ficheiro de dados '{file_path}' não foi encontrado.")
        return None

    try:
        df = pd.read_csv(file_path)
        df['timestamp'] = pd.to_datetime(df['timestamp'])
        df.set_index('timestamp', inplace=True)
        logging.info(f"Dados históricos carregados com sucesso de '{file_path}'. Total de {len(df)} registos.")
        return df
    except Exception as e:
        logging.error(f"Ocorreu um erro ao carregar os dados: {e}")
        return None