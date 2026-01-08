# src/backtest/engine.py

import pandas as pd
import logging
# ... (outras importações)
from src.utils.data_loader import DataLoader
# ... (outras importações)

class Backtester:
    def __init__(self, historical_data_path, config):
        self.config = config
        self.timeframe = config.get('DATA', 'TIMEFRAME', fallback='1h')

        # **REVERTIDO**: O DataLoader faz tudo no init.
        self.data_loader = DataLoader(historical_data_path, self.timeframe, config)
        self.aligned_data = self.data_loader.get_data()

        if self.aligned_data is None:
            raise ValueError("Não foi possível carregar ou alinhar os dados históricos.")

        self.main_strategy = MainStrategy(config)
        self.grid_strategy = GridStrategy(config, config.getfloat('TRADING', 'CAPITAL_INICIAL'))

        # ... (resto do __init__ inalterado) ...

    # ... (resto da classe inalterada) ...
