# tests/test_state_manager.py

import unittest
import os
import sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from src.core.state_manager import StateManager
import redis

class TestStateManager(unittest.TestCase):

    def setUp(self):
        """Prepara o ambiente de teste e a conexão com o Redis."""
        # Garante que estamos a usar o Redis de teste, não o de produção
        os.environ['REDIS_HOST'] = 'localhost'
        self.sm = StateManager()

        # Verifica se a conexão com o Redis foi bem-sucedida
        if not self.sm.is_connected():
            raise unittest.SkipTest("Não foi possível conectar ao Redis. A saltar os testes do StateManager.")

        # Limpa a base de dados de teste antes de cada teste
        self.sm.r.flushdb()

    def test_save_and_get_position(self):
        """Testa se uma posição pode ser guardada e recuperada corretamente."""
        symbol = "BTC/USDT"
        position_data = {"id": "123", "side": "LONG", "size": 0.1, "entry_price": 50000}

        self.sm.save_position(symbol, position_data)
        retrieved_position = self.sm.get_position(symbol)

        self.assertIsNotNone(retrieved_position)
        self.assertEqual(retrieved_position['side'], "LONG")
        self.assertEqual(retrieved_position['size'], 0.1)

    def test_get_all_positions(self):
        """Testa a recuperação de múltiplas posições."""
        positions = {
            "BTC/USDT": {"id": "1", "side": "LONG"},
            "ETH/USDT": {"id": "2", "side": "SHORT"}
        }
        for symbol, data in positions.items():
            self.sm.save_position(symbol, data)

        all_positions = self.sm.get_all_positions()

        self.assertEqual(len(all_positions), 2)
        # Verifica se os símbolos estão presentes nos resultados
        retrieved_symbols = {p['id'] for p in all_positions}
        self.assertIn('1', retrieved_symbols)
        self.assertIn('2', retrieved_symbols)

    def test_delete_position(self):
        """Testa se uma posição pode ser removida corretamente."""
        symbol = "BTC/USDT"
        position_data = {"id": "123", "side": "LONG"}

        self.sm.save_position(symbol, position_data)
        self.assertIsNotNone(self.sm.get_position(symbol))

        self.sm.delete_position(symbol)
        self.assertIsNone(self.sm.get_position(symbol))

    def test_pnl_management(self):
        """Testa a atualização e recuperação do P&L diário."""
        # O P&L deve começar em 0
        self.assertEqual(self.sm.get_daily_pnl(), 0.0)

        # Simula o fecho de duas trades
        self.sm.update_daily_pnl(150.50)
        self.sm.update_daily_pnl(-75.25)

        # Verifica o resultado final
        self.assertAlmostEqual(self.sm.get_daily_pnl(), 75.25)

if __name__ == '__main__':
    unittest.main()