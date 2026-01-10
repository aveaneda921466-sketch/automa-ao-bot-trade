# tests/test_drl_environment.py

import unittest
import pandas as pd
import numpy as np
import os
from src.drl.environment import TradingEnv
from gymnasium.utils.env_checker import check_env

class TestTradingEnv(unittest.TestCase):
    def setUp(self):
        """Prepara um DataFrame mock e inicializa o ambiente."""
        self.mock_data_path = 'tests/mock_drl_data.csv'
        num_rows = 200

        # O DataFrame necessita de todas as colunas numéricas esperadas pelo ambiente
        mock_df = pd.DataFrame({
            'timestamp': pd.to_datetime(pd.date_range(start='2023-01-01', periods=num_rows)),
            'open': np.random.rand(num_rows) * 100 + 1000,
            'high': np.random.rand(num_rows) * 100 + 1010,
            'low': np.random.rand(num_rows) * 100 + 990,
            'close': np.random.rand(num_rows) * 100 + 1000,
            'volume': np.random.rand(num_rows) * 1000,
            'macro_close': np.random.rand(num_rows) * 100 + 1000, # Adicionar colunas macro
            'regime_numeric': np.random.randint(-1, 2, size=num_rows)
        })
        mock_df.to_csv(self.mock_data_path, index=False)

        # Carregar o DataFrame e inicializar o ambiente
        loaded_df = pd.read_csv(self.mock_data_path)
        self.env = TradingEnv(loaded_df)

    def tearDown(self):
        """Limpa o ficheiro de dados mock após cada teste."""
        if os.path.exists(self.mock_data_path):
            os.remove(self.mock_data_path)

    def test_gymnasium_api_compliance(self):
        """Verifica a conformidade com a API do Gymnasium."""
        try:
            check_env(self.env)
        except Exception as e:
            self.fail(f"O check_env do Gymnasium falhou: {e}")

    def test_reset_method_returns_correct_shape(self):
        """Testa se o método reset retorna a observação com o shape correto."""
        obs, info = self.env.reset()
        expected_shape = (self.env.lookback_window * self.env.num_features,)
        self.assertEqual(obs.shape, expected_shape)
        self.assertIsInstance(info, dict)

    def test_step_method_returns_correct_format(self):
        """Testa se o método step retorna a tupla no formato correto."""
        self.env.reset()
        action = self.env.action_space.sample()
        result = self.env.step(action)
        self.assertEqual(len(result), 5) # obs, reward, done, truncated, info

if __name__ == '__main__':
    unittest.main()
