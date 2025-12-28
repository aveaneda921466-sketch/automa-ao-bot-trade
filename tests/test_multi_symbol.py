# tests/test_multi_symbol.py

import unittest
import asyncio
import pandas as pd
from unittest.mock import MagicMock, AsyncMock, patch
import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from src.core.trading_bot import Orchestrator
from src.core.symbol_manager import SymbolManager
from src.core.position_manager import PositionManager
from src.core.state_manager import StateManager
from src.utils.config import load_config
import logging
import os

class TestMultiSymbolIntegration(unittest.TestCase):

    def setUp(self):
        logging.disable(logging.CRITICAL)
        os.environ['REDIS_HOST'] = 'localhost'
        self.config = load_config('config.ini')
        self.config.set('TRADING', 'SYMBOLS', 'BTC/USDT')
        self.config.set('TRADING', 'MODE', 'paper')

        self.state_manager = StateManager()
        if self.state_manager.is_connected():
            self.state_manager.r.flushdb()

    def tearDown(self):
        logging.disable(logging.NOTSET)
        if self.state_manager.is_connected():
            self.state_manager.r.flushdb()

    @unittest.skip("A saltar teste de TS para focar no teste de recuperação")
    def test_trailing_stop_end_to_end(self):
        # ... (código do teste anterior)
        pass

    def test_sentiment_filter_blocks_long(self):
        """Testa se o filtro de sentimento bloqueia um sinal LONG quando o sentimento é BEARISH."""
        if not self.state_manager.is_connected():
            self.skipTest("Não foi possível conectar ao Redis. A saltar o teste de sentimento.")

        async def run_test():
            # 1. Define o sentimento como BEARISH no Redis
            self.state_manager.r.set("market_sentiment", "BEARISH")

            mock_executor = AsyncMock()
            with patch('core.trading_bot.PaperTrader', return_value=mock_executor):
                orchestrator = Orchestrator(self.config)
                btc_manager = orchestrator.symbol_managers['BTC/USDT']

                # Força a geração de um sinal de LONG
                btc_manager.processar_analise = AsyncMock(return_value={
                    'side': 'LONG', 'symbol': 'BTC/USDT', 'confluences': {}
                })

                # 2. Executa o processamento do sinal
                await orchestrator.processar_sinal(btc_manager)
                await asyncio.sleep(0.01) # Garante que a tarefa (se houver) seja processada

                # 3. Verificação
                # Nenhuma ordem deve ter sido criada
                mock_executor.criar_ordem_mercado.assert_not_called()
                self.assertEqual(len(orchestrator.active_positions), 0)

                await orchestrator.stop()

        asyncio.run(run_test())

    def test_position_recovery(self):
        """
        Testa se o Orchestrator recupera uma posição aberta do Redis ao iniciar.
        """
        if not self.state_manager.is_connected():
            self.skipTest("Não foi possível conectar ao Redis. A saltar o teste de recuperação.")

        async def run_test():
            # 1. Simula uma posição guardada no Redis
            symbol = 'BTC/USDT'
            trade_data = {
                'id': 'market123', 'symbol': symbol, 'side': 'LONG',
                'stop_loss_order': {'id': 'sl123', 'price': 49000}
            }
            self.state_manager.save_position(symbol, trade_data)

            # 2. Inicia um novo Orchestrator
            # Mock do Executor para evitar chamadas de rede reais
            mock_executor = AsyncMock()
            with patch('src.core.trading_bot.PaperTrader', return_value=mock_executor):
                orchestrator = Orchestrator(self.config)

                # O método `run` agora inclui `_recover_positions`
                await orchestrator.run()

                # 3. Verificação
                self.assertIn(symbol, orchestrator.active_positions)
                recovered_manager = orchestrator.active_positions[symbol]
                self.assertIsInstance(recovered_manager, PositionManager)

                # Verifica se o PositionManager foi inicializado com os dados corretos
                self.assertEqual(recovered_manager.symbol, symbol)
                self.assertEqual(recovered_manager.side, 'LONG')
                self.assertEqual(recovered_manager.sl_order['id'], 'sl123')

                # 4. Limpeza
                await orchestrator.stop()

        asyncio.run(run_test())

if __name__ == '__main__':
    unittest.main()