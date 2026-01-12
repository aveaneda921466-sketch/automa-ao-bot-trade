# run_live.py

import asyncio
import logging
import sys
import os

# Adiciona o diretório raiz ao path para que 'src' possa ser encontrado
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from src.core.trading_bot import Orchestrator
from src.utils.log_config import setup_logging
from src.utils.config import load_config

async def main():
    """
    Ponto de entrada principal para executar o orquestrador de trading.
    """
    setup_logging()
    config = load_config()

    orchestrator = Orchestrator(config)

    try:
        await orchestrator.run()
    except KeyboardInterrupt:
        logging.info("O orquestrador está a ser desligado...")
    except Exception as e:
        logging.error(f"Ocorreu um erro crítico no orquestrador: {e}", exc_info=True)
    finally:
        await orchestrator.stop()
        logging.info("Orquestrador desligado com sucesso.")

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logging.info("Execução interrompida pelo utilizador.")