# tests/test_guardian.py

import unittest
from unittest.mock import MagicMock
from configparser import ConfigParser
from src.core.guardian import Guardian
from src.core.state_manager import StateManager

class TestGuardian(unittest.TestCase):

    def setUp(self):
        """Prepara a configuração e os mocks."""
        self.config = ConfigParser()
        self.config.add_section('TRADING')
        self.config.set('TRADING', 'CAPITAL_INICIAL', '10000')

        self.config.add_section('GUARDIAN')
        self.config.set('GUARDIAN', 'ENABLED', 'true')

        # Gatilho de Janela de Tempo
        self.config.set('GUARDIAN', 'TIME_WINDOW_ENABLED', 'true')
        self.config.set('GUARDIAN', 'TIME_WINDOW_MINUTES', '60')
        self.config.set('GUARDIAN', 'TIME_WINDOW_LOSS_PCT', '1.0') # Perda de 1% = $100

        # Gatilho de Perdas Consecutivas
        self.config.set('GUARDIAN', 'CONSECUTIVE_LOSSES_ENABLED', 'true')
        self.config.set('GUARDIAN', 'CONSECUTIVE_LOSSES_THRESHOLD', '3')

        self.config.set('GUARDIAN', 'COOLDOWN_MINUTES', '120')

        # Mock do StateManager para evitar dependência do Redis
        self.mock_state_manager = MagicMock(spec=StateManager)
        self.mock_state_manager.is_connected.return_value = True
        self.mock_state_manager.set_key = MagicMock() # Adiciona o mock para o método set_key

    def test_initial_state_is_operational(self):
        """Verifica se o estado inicial do Guardian é OPERACIONAL."""
        guardian = Guardian(self.config, self.mock_state_manager)
        self.assertTrue(guardian.pode_operar())
        self.assertEqual(guardian.status, Guardian.OPERACIONAL)

    def test_consecutive_losses_trigger(self):
        """Testa se o gatilho de perdas consecutivas ativa o cooldown."""
        guardian = Guardian(self.config, self.mock_state_manager)

        self.assertTrue(guardian.pode_operar())

        # Simula 2 perdas (abaixo do limiar de 3)
        guardian.record_trade(-20)
        guardian.record_trade(-30)
        self.assertTrue(guardian.pode_operar(), "Guardian não deveria entrar em cooldown após 2 perdas.")

        # Simula a terceira perda
        guardian.record_trade(-15)

        # Verifica o estado
        self.assertFalse(guardian.pode_operar(), "Guardian deveria ter entrado em cooldown após 3 perdas consecutivas.")
        self.assertEqual(guardian.status, Guardian.EM_COOLDOWN)

    def test_consecutive_losses_reset_on_win(self):
        """Testa se a contagem de perdas consecutivas é resetada após um ganho."""
        guardian = Guardian(self.config, self.mock_state_manager)

        guardian.record_trade(-20)
        guardian.record_trade(-30)
        self.assertEqual(guardian.consecutive_losses, 2)

        # Trade com lucro
        guardian.record_trade(50)
        self.assertEqual(guardian.consecutive_losses, 0, "A contagem de perdas deveria ser resetada para 0.")

        # Mais uma perda
        guardian.record_trade(-10)
        self.assertEqual(guardian.consecutive_losses, 1)
        self.assertTrue(guardian.pode_operar())

    def test_time_window_loss_trigger(self):
        """Testa se o gatilho de perda na janela de tempo ativa o cooldown."""
        guardian = Guardian(self.config, self.mock_state_manager)

        # Limiar de perda é $100 (1% de $10000)
        guardian.record_trade(-40)
        guardian.record_trade(-50)
        self.assertTrue(guardian.pode_operar(), "Guardian não deveria entrar em cooldown com P&L de -90.")

        # Excede o limiar
        guardian.record_trade(-11) # Total P&L = -101

        self.assertFalse(guardian.pode_operar(), "Guardian deveria ter entrado em cooldown após exceder o limiar de perda.")
        self.assertEqual(guardian.status, Guardian.EM_COOLDOWN)

if __name__ == '__main__':
    unittest.main()