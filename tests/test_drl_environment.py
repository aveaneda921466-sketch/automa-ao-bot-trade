# tests/test_drl_environment.py

import unittest
import configparser
import pandas as pd
import numpy as np
import os # Importa o módulo os
from src.drl.environment import TradingEnv
from gymnasium.utils.env_checker import check_env

class TestTradingEnv(unittest.TestCase):
    def setUp(self):
        """Prepara um ficheiro de dados mock e a configuração."""
        self.config = configparser.ConfigParser()
        self.mock_data_path = 'tests/mock_data.csv'
        self.config.read_dict({
            'DATA': {'FILENAME': self.mock_data_path, 'TIMEFRAME': '1h'},
            'STRATEGY': {'MACRO_EMA_PERIOD': '50'},
            'TRADING': {'CAPITAL_INICIAL': '10000'},
            'BACKTEST': {'TAXA_PCT': '0.04'},
            'DRL_ENV': {'LOOKBACK_WINDOW_SIZE': '60'}
        })

        # Cria um ficheiro CSV mock
        num_rows = 200
        mock_df = pd.DataFrame({
            'timestamp': pd.to_datetime(pd.date_range(start='2023-01-01', periods=num_rows)),
            'open': np.random.rand(num_rows) * 100 + 1000,
            'high': np.random.rand(num_rows) * 100 + 1010,
            'low': np.random.rand(num_rows) * 100 + 990,
            'close': np.random.rand(num_rows) * 100 + 1000,
            'volume': np.random.rand(num_rows) * 1000,
        })
        mock_df.to_csv(self.mock_data_path, index=False)

        try:
            self.env = TradingEnv(self.config)
        except Exception as e:
            self.fail(f"A inicialização do TradingEnv falhou: {e}")

    def tearDown(self):
        """Limpa o ficheiro de dados mock após cada teste."""
        if os.path.exists(self.mock_data_path):
            os.remove(self.mock_data_path)

    def test_gymnasium_api_compliance(self):
        """Verifica a conformidade com a API do Gymnasium."""
        if self.env.df is None:
            self.skipTest("O ambiente não foi inicializado corretamente devido à falta de dados.")
        try:
            check_env(self.env)
        except Exception as e:
            self.fail(f"O check_env do Gymnasium falhou: {e}")

    def test_reset_method(self):
        """Testa o método reset."""
        if self.env.df is None:
            self.skipTest("O ambiente não foi inicializado corretamente.")
        obs, info = self.env.reset()
        self.assertEqual(obs.shape, self.env.observation_space.shape)

    def test_step_method(self):
        """Testa o método step."""
        if self.env.df is None:
            self.skipTest("O ambiente não foi inicializado corretamente.")
        self.env.reset()
        action = self.env.action_space.sample()
        result = self.env.step(action)
        self.assertEqual(len(result), 5)

if __name__ == '__main__':
    unittest.main()
