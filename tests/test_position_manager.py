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
            manager.start()
            manager._check_and_update_ts()
            await asyncio.sleep(0.01) # Allow tasks to run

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
            manager.start()
            manager._check_and_update_ts()
            await asyncio.sleep(0.01) # Allow tasks to run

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

            manager.start()
            manager._check_and_update_ts()
            await asyncio.sleep(0.01) # Allow tasks to run

            self.mock_executor.update_stop_loss.assert_not_called()
            self.assertEqual(manager.current_stop_loss, initial_sl)

        asyncio.run(run_test())

    def test_partial_take_profit_and_be_flow(self):
        """
        Testa o ciclo completo: TP1 é atingido, BE é acionado, TP2 é atingido.
        """
        async def run_test():
            # 1. Configuração da Posição com 2 TPs
            entry_price = 40000
            sl_price = 39800
            tp1_price = 40200 # 1R
            tp2_price = 40400 # 2R

            trade_data = {
                'symbol': 'BTC/USDT', 'side': 'LONG', 'entry_price': entry_price, 'amount': 2.0,
                'stop_loss_order': {'id': 'sl123', 'price': sl_price},
                'take_profit_orders': [
                    {'id': 'tp1', 'price': tp1_price, 'amount': 1.0},
                    {'id': 'tp2', 'price': tp2_price, 'amount': 1.0},
                ]
            }
            self.mock_executor.update_stop_loss = AsyncMock(return_value={'id': 'sl124', 'price': entry_price})

            manager = PositionManager(trade_data, self.mock_symbol_manager, self.mock_executor, self.config)
            manager.start()

            # 2. Simula o TP1 a ser atingido
            closed_tp1_order = {'id': 'tp1', 'amount': 1.0}
            manager.on_trade_closed(closed_tp1_order)
            await asyncio.sleep(0.01) # Dá tempo para a tarefa de atualização do SL ser executada

            # 3. Verificações após TP1
            self.assertEqual(manager.current_position_size, 1.0)
            self.assertEqual(len(manager.active_tp_orders), 1)
            self.assertEqual(manager.active_tp_orders[0]['id'], 'tp2')
            self.assertTrue(manager.be_triggered)
            # Verifica se o SL foi movido para o preço de entrada (break-even)
            self.mock_executor.update_stop_loss.assert_called_once_with('sl123', 'BTC/USDT', entry_price)

            # 4. Simula o TP2 a ser atingido
            closed_tp2_order = {'id': 'tp2', 'amount': 1.0}
            manager.on_trade_closed(closed_tp2_order)
            await asyncio.sleep(0.01)

            # 5. Verificações Finais
            self.assertAlmostEqual(manager.current_position_size, 0.0)
            self.assertEqual(len(manager.active_tp_orders), 0)
            self.assertFalse(manager.is_running()) # O manager deve parar após fechar a posição

        asyncio.run(run_test())

if __name__ == '__main__':
    unittest.main()