# utils/data_loader.py

import pandas as pd
import logging

def load_historical_data(filepath):
    """
    Carrega os dados históricos de um ficheiro CSV e prepara-os para o backtest.

    Args:
        filepath (str): O caminho para o ficheiro CSV.

    Returns:
        pd.DataFrame: DataFrame com os dados históricos, indexado por timestamp
                      e com as colunas formatadas, ou None se ocorrer um erro.
    """
    try:
        logging.info(f"A carregar dados históricos de: {filepath}")

        # Carrega os dados
        data = pd.read_csv(filepath)

        # --- Validação e Formatação ---
        required_columns = ['timestamp', 'open', 'high', 'low', 'close', 'volume']
        if not all(col in data.columns for col in required_columns):
            logging.error(f"O ficheiro CSV tem de conter as seguintes colunas: {required_columns}")
            return None

        # Converte o timestamp para datetime e define como índice
        data['timestamp'] = pd.to_datetime(data['timestamp'])
        data.set_index('timestamp', inplace=True)

        # Garante que os tipos de dados estão corretos (float)
        for col in ['open', 'high', 'low', 'close', 'volume']:
            data[col] = pd.to_numeric(data[col], errors='coerce')

        # Remove linhas com valores em falta que possam ter sido introduzidos
        data.dropna(inplace=True)

        # Ordena os dados pelo índice de tempo
        data.sort_index(inplace=True)

        logging.info(f"Dados históricos carregados com sucesso: {len(data)} velas de {data.index.min()} a {data.index.max()}")

        return data

    except FileNotFoundError:
        logging.error(f"Erro: O ficheiro de dados históricos '{filepath}' não foi encontrado.")
        return None
    except Exception as e:
        logging.error(f"Ocorreu um erro inesperado ao carregar os dados históricos: {e}", exc_info=True)
        return None