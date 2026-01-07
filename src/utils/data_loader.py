# src/utils/data_loader.py

import pandas as pd
import logging

class DataLoader:
    """
    Carrega e processa dados históricos para análise multi-timeframe, alinhando
    os dados de um tempo gráfico principal (para sinais) com dados macro
    (diários, para contexto).
    """
    def __init__(self, filepath, timeframe):
        """
        Inicializa o DataLoader.

        Args:
            filepath (str): O caminho para o ficheiro CSV com os dados do tempo gráfico principal.
            timeframe (str): O tempo gráfico principal (ex: '1h', '15m'). Não é usado
                             diretamente nos cálculos, mas armazenado para referência.
        """
        self.filepath = filepath
        self.timeframe = timeframe
        self.main_data = None
        self.macro_data = None
        self.aligned_data = None

        self._load_main_data()
        if self.main_data is not None:
            self._generate_macro_data()
            self._align_data()

    def _load_main_data(self):
        """Carrega e prepara os dados do tempo gráfico principal."""
        try:
            logging.info(f"A carregar dados históricos de: {self.filepath}")

            data = pd.read_csv(self.filepath)

            required_columns = ['timestamp', 'open', 'high', 'low', 'close', 'volume']
            if not all(col in data.columns for col in required_columns):
                logging.error(f"O ficheiro CSV tem de conter as seguintes colunas: {required_columns}")
                return

            data['timestamp'] = pd.to_datetime(data['timestamp'])
            data.set_index('timestamp', inplace=True)

            for col in ['open', 'high', 'low', 'close', 'volume']:
                data[col] = pd.to_numeric(data[col], errors='coerce')

            data.dropna(inplace=True)
            data.sort_index(inplace=True)

            logging.info(f"Dados principais carregados: {len(data)} velas de {data.index.min()} a {data.index.max()}")
            self.main_data = data

        except FileNotFoundError:
            logging.error(f"Erro: O ficheiro de dados históricos '{self.filepath}' não foi encontrado.")
        except Exception as e:
            logging.error(f"Ocorreu um erro inesperado ao carregar os dados: {e}", exc_info=True)

    def _generate_macro_data(self):
        """Gera os dados macro (diários) a partir dos dados principais."""
        if self.main_data is None:
            return

        logging.info("A gerar dados macro (diários) a partir dos dados principais...")

        # 'D' para diário (daily)
        resample_rule = 'D'

        # Garante que os dias são completos para evitar velas parciais
        self.macro_data = self.main_data.resample(resample_rule, label='left', closed='left').agg({
            'open': 'first',
            'high': 'max',
            'low': 'min',
            'close': 'last',
            'volume': 'sum'
        })
        self.macro_data.dropna(inplace=True)
        logging.info(f"Dados macro gerados: {len(self.macro_data)} velas.")

    def _align_data(self):
        """Alinha os dados principais com os dados macro."""
        if self.main_data is None or self.macro_data is None:
            return

        logging.info("A alinhar dados principais e macro...")

        # Renomeia as colunas macro para evitar conflitos
        df_macro_renamed = self.macro_data.rename(columns=lambda x: f"macro_{x}")

        # Usa merge_asof para mapear cada vela principal para a sua vela diária correspondente
        self.aligned_data = pd.merge_asof(
            self.main_data.sort_index(),
            df_macro_renamed.sort_index(),
            left_index=True,
            right_index=True,
            direction='forward' # Garante que usamos os dados do dia que está a decorrer
        )

        # Remove linhas onde ainda não há dados macro disponíveis
        self.aligned_data.dropna(inplace=True)
        logging.info(f"Dados alinhados com sucesso. Total de velas prontas para backtest: {len(self.aligned_data)}")

    def get_data(self):
        """Retorna o DataFrame final com os dados alinhados."""
        return self.aligned_data

# A função original foi descontinuada em favor da classe DataLoader.
# Pode ser removida ou mantida para compatibilidade, se necessário.
def load_historical_data(filepath):
    """
    Função legada para carregar dados históricos.
    Recomenda-se o uso da classe DataLoader para novas implementações.
    """
    loader = DataLoader(filepath, timeframe='N/A')
    return loader.main_data
