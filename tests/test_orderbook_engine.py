# tests/test_orderbook_engine.py

import unittest
import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from src.orderflow.orderbook_engine import OrderbookEngine

class TestOrderbookEngine(unittest.TestCase):

    def setUp(self):
        """Prepara o ambiente para cada teste."""
        self.engine = OrderbookEngine('BTC/USDT')
        self.sample_data = [
          {
            "asks": [
              ["40001.1", "10", "0", "4"],    # 400,011 USD
              ["40001.0", "25", "0", "2"],    # 1,000,025 USD (Ask Wall)
              ["40000.0", "2.1", "0", "3"]
            ],
            "bids": [
              ["39999.9", "15", "0", "3"],    # 599,998.5 USD (Bid Wall)
              ["39999.8", "2.5", "0", "1"],
              ["39990.0", "0.1", "0", "6"]
            ],
            "ts": "1639946888123"
          }
        ]

    def test_update_book(self):
        """Testa se o livro de ordens é atualizado corretamente."""
        self.engine.update_book(self.sample_data)

        # Verifica se as bids e asks foram preenchidas
        self.assertGreater(len(self.engine.bids), 0)
        self.assertGreater(len(self.engine.asks), 0)

        # Verifica um valor específico
        self.assertEqual(self.engine.bids[39999.9], 15.0)
        self.assertEqual(self.engine.asks[40001.0], 25.0)

    def test_find_liquidity_walls_detection(self):
        """Testa a deteção de paredes de liquidez quando elas existem."""
        self.engine.update_book(self.sample_data)

        # Limiar que deve detetar as paredes no sample_data
        walls = self.engine.find_liquidity_walls(wall_threshold_usd=500000)

        self.assertEqual(len(walls['bid_walls']), 1)
        self.assertEqual(walls['bid_walls'][0]['price'], 39999.9)
        self.assertAlmostEqual(walls['bid_walls'][0]['value_usd'], 599998.5)

        self.assertEqual(len(walls['ask_walls']), 1)
        self.assertEqual(walls['ask_walls'][0]['price'], 40001.0)
        self.assertAlmostEqual(walls['ask_walls'][0]['value_usd'], 1000025.0)

    def test_find_liquidity_walls_no_detection(self):
        """Testa que nenhuma parede é detetada se o limiar for demasiado alto."""
        self.engine.update_book(self.sample_data)

        # Limiar muito alto
        walls = self.engine.find_liquidity_walls(wall_threshold_usd=2000000)

        self.assertEqual(len(walls['bid_walls']), 0)
        self.assertEqual(len(walls['ask_walls']), 0)

    def test_empty_book_data(self):
        """Testa o comportamento com dados de livro de ordens vazios."""
        self.engine.update_book([]) # Lista vazia
        walls = self.engine.find_liquidity_walls(wall_threshold_usd=100000)
        self.assertEqual(len(walls['bid_walls']), 0)
        self.assertEqual(len(walls['ask_walls']), 0)

        self.engine.update_book([{"bids": [], "asks": []}]) # Snapshot vazio
        walls = self.engine.find_liquidity_walls(wall_threshold_usd=100000)
        self.assertEqual(len(walls['bid_walls']), 0)
        self.assertEqual(len(walls['ask_walls']), 0)

if __name__ == '__main__':
    unittest.main()
