# tests/test_integration_mvp.py

import unittest
import asyncio
from unittest.mock import patch
import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from src.core.trading_bot import Orchestrator
from src.utils.config import load_config
import logging

class TestIntegrationMVP(unittest.TestCase):

    def test_arranque_completo_do_orquestrador(self):
        """
        Testa se o Orquestrador consegue arrancar com todos os módulos
        e correr por um curto período sem erros fatais.
        """
        logging.disable(logging.CRITICAL)

        async def run_orchestrator_test():
            try:
                config = load_config()
                config.set('TRADING', 'SYMBOLS', 'BTC/USDT,ETH/USDT')

                # Faz o mock das dependências externas (StateManager e ETFFlowEngine)
                with patch('src.core.trading_bot.StateManager') as mock_state, \
                     patch('src.core.trading_bot.ETFFlowEngine') as mock_etf:

                    mock_state.return_value.is_connected.return_value = False
                    mock_etf.return_value.get_market_bias.return_value = 'NEUTRAL'

                    orchestrator = Orchestrator(config)

                    run_task = asyncio.create_task(orchestrator.run())
                await asyncio.sleep(5)
                await orchestrator.stop()
                run_task.cancel()

                return True
            except Exception as e:
                self.fail(f"O orquestrador falhou durante a inicialização: {e}")

        success = asyncio.run(run_orchestrator_test())
        self.assertTrue(success)

        logging.disable(logging.NOTSET)

if __name__ == '__main__':
    unittest.main()