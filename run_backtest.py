# run_backtest.py

import argparse
import logging
from src.utils.config import load_config
from src.backtest.engine import Backtester

# Configuração básica do logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("backtest.log"),
        logging.StreamHandler()
    ]
)

def main():
    """
    Ponto de entrada para executar o backtest a partir da linha de comando.
    """
    parser = argparse.ArgumentParser(description="Executa o backtest da estratégia de trading.")
    parser.add_argument(
        '--config',
        type=str,
        default='configs/config-backtest.ini',
        help='Caminho para o ficheiro de configuração.'
    )
    args = parser.parse_args()

    logging.info(f"A carregar configuração de: {args.config}")
    config = load_config(args.config)
    if not config:
        logging.error("Não foi possível carregar a configuração. A sair.")
        return

    # Obtém o caminho dos dados históricos a partir da configuração
    historical_data_path = config.get('DATA', 'FILENAME', fallback=None)
    if not historical_data_path:
        logging.error("O caminho para os dados históricos ('FILENAME') não está definido na configuração.")
        return

    try:
        logging.info(f"A utilizar dados históricos de: {historical_data_path}")

        # Cria e executa o backtester
        backtester = Backtester(historical_data_path, config)
        results = backtester.run()

        if results is not None:
            logging.info("Execução do backtest concluída com sucesso.")
        else:
            logging.warning("A execução do backtest terminou sem resultados.")

    except Exception as e:
        logging.error(f"Ocorreu um erro crítico durante o backtest: {e}", exc_info=True)

if __name__ == '__main__':
    main()