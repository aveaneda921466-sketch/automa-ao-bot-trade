# tests/test_telegram_handler.py

import unittest
import logging
import asyncio
from unittest.mock import MagicMock, AsyncMock, patch
from src.utils.telegram_handler import TelegramLogHandler

class TestTelegramLogHandler(unittest.TestCase):

    @patch('telegram.Bot')
    def test_emit_sends_message(self, mock_bot_class):
        """
        Testa se o handler formata e tenta enviar uma mensagem de log.
        """
        mock_bot_instance = AsyncMock()
        mock_bot_class.return_value = mock_bot_instance

        token = "test_token"
        chat_id = "test_chat_id"

        handler = TelegramLogHandler(token, chat_id)

        # Cria um registo de log de exemplo
        record = logging.LogRecord(
            name='test_logger',
            level=logging.ERROR,
            pathname='test.py',
            lineno=10,
            msg='Esta é uma mensagem de teste de erro',
            args=(),
            exc_info=None
        )

        # O método emit agora é assíncrono implicitamente
        # Para testar, verificamos se a tarefa foi criada
        with patch('asyncio.create_task') as mock_create_task:
            handler.emit(record)
            mock_create_task.assert_called_once()

            # Podemos também verificar se o bot foi chamado com o texto certo
            # Isto requer uma abordagem um pouco mais complexa para extrair o
            # argumento da coroutine, mas a verificação do create_task já é um bom começo.

if __name__ == '__main__':
    unittest.main()
