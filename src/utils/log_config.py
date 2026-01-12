# utils/logging.py

import logging
import sys
from src.utils.telegram_handler import TelegramLogHandler
from src.utils.config import load_config

def setup_logging(log_level=logging.INFO, log_file='trading_bot.log'):
    """
    Configura o sistema de logging, incluindo o handler para o Telegram.
    """
    # Configuração do logger raiz
    root_logger = logging.getLogger()
    root_logger.setLevel(log_level)

    # Remove handlers existentes para evitar duplicação de logs
    if root_logger.hasHandlers():
        root_logger.handlers.clear()

    # Formato do log
    log_format = logging.Formatter('%(asctime)s - %(levelname)s - %(module)s - %(message)s')

    # Handler para a consola
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(log_format)
    root_logger.addHandler(console_handler)

    # Handler para o ficheiro
    file_handler = logging.FileHandler(log_file, mode='a', encoding='utf-8')
    file_handler.setFormatter(log_format)
    root_logger.addHandler(file_handler)

    # Handler para o Telegram (apenas para erros e critical)
    try:
        config = load_config()
        token = config.get('TELEGRAM', 'BOT_TOKEN', fallback=None)
        chat_id = config.get('TELEGRAM', 'CHAT_ID', fallback=None)

        if token and chat_id:
            telegram_handler = TelegramLogHandler(token, chat_id)
            telegram_handler.setLevel(logging.ERROR)
            telegram_handler.setFormatter(log_format)
            root_logger.addHandler(telegram_handler)
            logging.info("Handler de logging para o Telegram configurado.")
        else:
            logging.warning("Credenciais do Telegram não encontradas. O logging para o Telegram está desativado.")
    except Exception as e:
        logging.error(f"Não foi possível configurar o handler do Telegram: {e}")

    logging.info("--- Sistema de Logging Configurado ---")

# Exemplo de uso
if __name__ == '__main__':
    setup_logging()
    logging.info("Esta é uma mensagem de informação.")
    logging.warning("Esta é uma mensagem de aviso.")
    logging.error("Esta é uma mensagem de erro.")