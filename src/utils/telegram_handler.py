# src/utils/telegram_handler.py

import logging
import telegram
import asyncio

class TelegramLogHandler(logging.Handler):
    """
    Um handler de logging que envia mensagens para um chat do Telegram.
    """
    def __init__(self, token: str, chat_id: str):
        super().__init__()
        if not token or not chat_id:
            raise ValueError("O token do bot do Telegram e o ID do chat são obrigatórios.")

        # Usamos a nova API assíncrona do python-telegram-bot
        self.bot = telegram.Bot(token=token)
        self.chat_id = chat_id

    def emit(self, record: logging.LogRecord):
        """
        Formata e envia a mensagem de log.
        A chamada à API é agendada no loop de eventos para não bloquear.
        """
        log_entry = self.format(record)

        # Remove informações sensíveis ou demasiado verbosas, se necessário
        # (ex: tracebacks completos podem ser demasiado longos)
        if len(log_entry) > 4096:
            log_entry = log_entry[:4090] + "..."

        try:
            # Cria uma tarefa para enviar a mensagem de forma não bloqueante
            asyncio.create_task(self.bot.send_message(chat_id=self.chat_id, text=log_entry))
        except Exception as e:
            # Não podemos logar um erro daqui, pois criaria um loop infinito.
            # Apenas imprimimos para a consola.
            print(f"ERRO CRÍTICO: Não foi possível enviar o log para o Telegram: {e}")

# Exemplo de uso (para teste manual)
async def main_test():
    # Substituir com os seus dados de teste
    TEST_TOKEN = "YOUR_TELEGRAM_BOT_TOKEN"
    TEST_CHAT_ID = "YOUR_TELEGRAM_CHAT_ID"

    # Configura um logger de teste
    logger = logging.getLogger(__name__)
    logger.setLevel(logging.ERROR)

    # Adiciona o handler
    handler = TelegramLogHandler(TEST_TOKEN, TEST_CHAT_ID)
    formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    handler.setFormatter(formatter)
    logger.addHandler(handler)

    # Envia uma mensagem de erro de teste
    logger.error("Esta é uma mensagem de erro de teste do bot de trading!")

    # Dá tempo para a mensagem ser enviada
    await asyncio.sleep(2)

if __name__ == "__main__":
    # Para testar, descomente a linha abaixo e preencha as suas credenciais
    # asyncio.run(main_test())
    pass