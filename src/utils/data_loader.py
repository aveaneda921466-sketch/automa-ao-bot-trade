# src/utils/data_loader.py

import pandas as pd
import logging
from src.regime.market_regime import MarketRegimeDetector

class DataLoader:
    """
    Carrega, processa e enriquece dados históricos no momento da inicialização.
    """
    def __init__(self, filepath, timeframe, config):
        self.filepath = filepath
        self.timeframe = timeframe
        self.config = config
        self.main_data = None
        self.macro_data = None
        self.aligned_data = None

        # Volta a chamar tudo no init
        if self._load_main_data():
            self._generate_macro_data()
            self._align_data()
            self._add_regime_features()

    def _load_main_data(self):
        try:
            logging.info(f"A carregar dados de: {self.filepath}")
            self.main_data = pd.read_csv(self.filepath)
            # ... (lógica de formatação existente) ...
            return True
        except FileNotFoundError:
            logging.error(f"Ficheiro de dados não encontrado: {self.filepath}")
            self.main_data = None
            return False
        except Exception as e:
            logging.error(f"Erro ao carregar dados: {e}")
            self.main_data = None
            return False

    def _generate_macro_data(self):
        if self.main_data is None: return
        # ... (código existente) ...

    def _align_data(self):
        if self.main_data is None: return
        # ... (código existente) ...

    def _add_regime_features(self):
        if self.aligned_data is None: return
        # ... (código existente) ...

    def get_data(self):
        return self.aligned_data
