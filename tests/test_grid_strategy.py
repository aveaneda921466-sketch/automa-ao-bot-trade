# tests/test_grid_strategy.py

import unittest
import pandas as pd
import configparser
from src.strategy.grid_strategy import GridStrategy

class TestGridStrategy(unittest.TestCase):
    def setUp(self):
        """Prepara o ambiente para cada teste."""
        self.config = configparser.ConfigParser()
        self.config.add_section('GRID_STRATEGY')
        self.config.set('GRID_STRATEGY', 'GRID_LEVELS', '5')
        self.config.set('GRID_STRATEGY', 'GRID_RANGE_LOOKBACK', '10')
        self.config.set('GRID_STRATEGY', 'GRID_STOP_LOSS_FACTOR', '1.5')

        # Cria dados de teste simulando um canal lateral
        data = {
            'timestamp': pd.to_datetime(pd.date_range(start='2023-01-01', periods=20)),
            'open': [100] * 20,
            'high': [105, 106, 105, 107, 105, 106, 105, 108, 105, 106, 105, 107, 105, 106, 105, 108, 105, 106, 105, 110],
            'low': [95, 96, 95, 94, 95, 96, 95, 92, 95, 96, 95, 94, 95, 96, 95, 92, 95, 96, 95, 90],
            'close': [101] * 20
        }
        self.historical_data = pd.DataFrame(data).set_index('timestamp')
        self.capital_inicial = 10000
        self.grid_strategy = GridStrategy(self.config, self.capital_inicial)

    def test_iniciar_nova_grelha_define_canal_corretamente(self):
        """Verifica se o canal é definido com base nos máximos e mínimos do lookback."""
        candle = self.historical_data.iloc[-1]

        # Usa os primeiros 10 pontos de dados para o lookback
        lookback_data = self.historical_data.iloc[:10]

        self.grid_strategy.iniciar_nova_grelha(candle, lookback_data)

        self.assertTrue(self.grid_strategy.active_grid)
        self.assertEqual(self.grid_strategy.channel_high, 108) # Máximo dos primeiros 10
        self.assertEqual(self.grid_strategy.channel_low, 92)   # Mínimo dos primeiros 10

    def test_iniciar_nova_grelha_cria_grelha_correta(self):
        """Verifica se o número correto de linhas da grelha é criado."""
        candle = self.historical_data.iloc[-1]
        lookback_data = self.historical_data.iloc[:10]

        self.grid_strategy.iniciar_nova_grelha(candle, lookback_data)

        # GRID_LEVELS = 5, então esperamos 5 ordens de compra e 5 de venda
        self.assertEqual(len(self.grid_strategy.grid_lines), 10)

        # Verifica se os preços da grelha estão dentro do canal
        for line in self.grid_strategy.grid_lines:
            self.assertGreaterEqual(line['price'], 92)
            self.assertLessEqual(line['price'], 108)

    def test_resetar_grelha_limpa_o_estado(self):
        """Verifica se o reset da grelha limpa todas as variáveis de estado."""
        candle = self.historical_data.iloc[-1]
        lookback_data = self.historical_data.iloc[:10]

        self.grid_strategy.iniciar_nova_grelha(candle, lookback_data)
        self.assertTrue(self.grid_strategy.active_grid)

        self.grid_strategy.resetar_grelha()

        self.assertFalse(self.grid_strategy.active_grid)
        self.assertIsNone(self.grid_strategy.channel_high)
        self.assertIsNone(self.grid_strategy.channel_low)
        self.assertIsNone(self.grid_strategy.channel_stop_loss)
        self.assertEqual(len(self.grid_strategy.grid_lines), 0)

if __name__ == '__main__':
    unittest.main()
