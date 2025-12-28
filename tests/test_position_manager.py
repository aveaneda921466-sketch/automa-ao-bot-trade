# tests/test_position_manager.py

import unittest
import asyncio
from unittest.mock import MagicMock, AsyncMock
import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from src.core.position_manager import PositionManager
from src.utils.config import load_config

class TestPositionManager(unittest.TestCase):

    def setUp(self):
        """Prepara o ambiente para cada teste."""
        self.config = load_config('config.ini')
        self.mock_symbol_manager = MagicMock()
        self.mock_executor = MagicMock()

    def test_long_position_trailing_stop(self):
        """
        Testa se o SL de uma posição LONG é movido para cima quando
        um novo swing low mais alto é detetado.
        """
        async def run_test():
            # 1. Configuração da Posição
            trade_data = {
                'symbol': 'BTC/USDT',
                'side': 'LONG',
                'stop_loss_order': {'id': 'sl123', 'price': 30000}
            }
            manager = PositionManager(trade_data, self.mock_symbol_manager, self.mock_executor, self.config)

            # 2. Simula a Análise SMC com um novo Swing Low
            new_swing_low = 30500
            self.mock_symbol_manager.get_latest_smc_analysis.return_value = {
                'last_swing_low': new_swing_low,
                'last_swing_high': 32000
            }

            # Mock para a chamada do executor
            self.mock_executor.update_stop_loss = AsyncMock(return_value={'id': 'sl124', 'price': new_swing_low})

            # 3. Executa a Lógica
            await manager._check_and_update_sl()

            # 4. Verificação
            self.mock_executor.update_stop_loss.assert_called_once_with('sl123', 'BTC/USDT', new_swing_low)
            self.assertEqual(manager.current_stop_loss, new_swing_low)
            self.assertEqual(manager.sl_order['id'], 'sl124')

        asyncio.run(run_test())

    def test_short_position_trailing_stop(self):
        """
        Testa se o SL de uma posição SHORT é movido para baixo quando
        um novo swing high mais baixo é detetado.
        """
        async def run_test():
            # 1. Configuração da Posição
            trade_data = {
                'symbol': 'BTC/USDT',
                'side': 'SHORT',
                'stop_loss_order': {'id': 'sl456', 'price': 32000}
            }
            manager = PositionManager(trade_data, self.mock_symbol_manager, self.mock_executor, self.config)

            # 2. Simula a Análise SMC com um novo Swing High
            new_swing_high = 31500
            self.mock_symbol_manager.get_latest_smc_analysis.return_value = {
                'last_swing_low': 30000,
                'last_swing_high': new_swing_high
            }

            self.mock_executor.update_stop_loss = AsyncMock(return_value={'id': 'sl457', 'price': new_swing_high})

            # 3. Executa a Lógica
            await manager._check_and_update_sl()

            # 4. Verificação
            self.mock_executor.update_stop_loss.assert_called_once_with('sl456', 'BTC/USDT', new_swing_high)
            self.assertEqual(manager.current_stop_loss, new_swing_high)

    def test_sl_not_moved_if_not_favorable(self):
        """Testa se o SL não é movido se o novo swing point não for melhor."""
        async def run_test():
            initial_sl = 30000
            trade_data = {'symbol': 'BTC/USDT', 'side': 'LONG', 'stop_loss_order': {'id': 'sl789', 'price': initial_sl}}
            manager = PositionManager(trade_data, self.mock_symbol_manager, self.mock_executor, self.config)

            # Simula um swing low que está *abaixo* do SL atual
            self.mock_symbol_manager.get_latest_smc_analysis.return_value = {'last_swing_low': 29500}
            self.mock_executor.update_stop_loss = AsyncMock()

            await manager._check_and_update_sl()

            self.mock_executor.update_stop_loss.assert_not_called()
            self.assertEqual(manager.current_stop_loss, initial_sl)

        asyncio.run(run_test())

if __name__ == '__main__':
    unittest.main()