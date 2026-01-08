# src/drl/environment.py

import gymnasium as gym
import numpy as np
import pandas as pd
import logging # <-- CORREÇÃO: Adiciona a importação em falta
from gymnasium import spaces
from src.utils.data_loader import DataLoader

class TradingEnv(gym.Env):
    # ... (docstring inalterado) ...
    metadata = {'render_modes': ['human']}

    def __init__(self, config):
        super().__init__()
        self.config = config

        self.action_space = None
        self.observation_space = None
        self.df = None

        try:
            data_path = config.get('DATA', 'FILENAME')
            timeframe = config.get('DATA', 'TIMEFRAME')

            self.data_loader = DataLoader(data_path, timeframe, config)
            self.df = self.data_loader.get_data()

            if self.df is None:
                logging.error(f"Não foi possível carregar os dados para o TradingEnv a partir de {data_path}.")
                return

            self.df = self.df.copy()

            # ... (lógica de inicialização dos espaços, etc.) ...

            self.action_space = spaces.Box(low=0, high=1, shape=(2,), dtype=np.float32)
            self.observation_space = spaces.Box(low=-np.inf, high=np.inf,
                                                shape=(self.lookback_window, self.num_features),
                                                dtype=np.float32)
        except Exception as e:
            logging.error(f"Erro ao inicializar o TradingEnv: {e}")

    # ... (resto da classe inalterada) ...
