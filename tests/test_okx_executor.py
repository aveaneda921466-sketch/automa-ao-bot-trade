# tests/test_okx_executor.py

import unittest
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch
import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from src.exchange.okx_executor import OKXExecutor
from src.utils.config import load_config

class TestOKXExecutorSpreadFilter(unittest.TestCase):

    def setUp(self):
        self.config = load_config('config.ini')
        self.config.set('RISK', 'MAX_SPREAD_PCT', '0.1')
        self.mock_on_close = MagicMock()

    def test_ordem_permitida_com_spread_baixo(self):
        """Testa se a ordem é criada quando o spread está dentro do limite."""
        async def run_test():
            mock_exchange = AsyncMock()
            mock_exchange.fetch_ticker.return_value = {'bid': 1000.0, 'ask': 1000.5}
            mock_exchange.create_order.return_value = {'id': '123'}

            with patch('ccxt.async_support.okx', return_value=mock_exchange):
                executor = OKXExecutor(self.config, self.mock_on_close)
                order = await executor.criar_ordem_mercado('BTC/USDT', 'buy', 0.1)

                self.assertIsNotNone(order)
                mock_exchange.create_order.assert_called_once()
                await executor.fechar_conexao()

        asyncio.run(run_test())

    def test_ordem_abortada_com_spread_alto(self):
        """Testa se a ordem é abortada quando o spread excede o limiar."""
        async def run_test():
            mock_exchange = AsyncMock()
            mock_exchange.fetch_ticker.return_value = {'bid': 1000.0, 'ask': 1002.0}

            with patch('ccxt.async_support.okx', return_value=mock_exchange):
                executor = OKXExecutor(self.config, self.mock_on_close)
                order = await executor.criar_ordem_mercado('BTC/USDT', 'buy', 0.1)

                self.assertIsNone(order)
                mock_exchange.create_order.assert_not_called()
                await executor.fechar_conexao()

        asyncio.run(run_test())

if __name__ == '__main__':
    unittest.main()