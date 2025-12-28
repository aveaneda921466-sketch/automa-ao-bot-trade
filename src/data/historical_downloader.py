# data/historical_downloader.py

import ccxt
import pandas as pd
import argparse
import time
import os
import logging

# Configuração básica de logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

def download_historical_data(symbol, timeframe, start_date, output_file):
    """
    Faz o download de dados históricos da OKX e guarda num ficheiro CSV.
    """
    exchange = ccxt.okx()

    # Converte a data de início para timestamp em milissegundos
    since = exchange.parse8601(start_date)

    all_ohlcv = []

    while True:
        try:
            # OKX usa 'limit' para o número de velas, o máximo é 300
            ohlcv = exchange.fetch_ohlcv(symbol, timeframe, since, limit=300)

            if not ohlcv:
                break

            all_ohlcv.extend(ohlcv)

            # Atualiza 'since' para o timestamp da última vela + 1ms para a próxima chamada
            last_timestamp = ohlcv[-1][0]
            since = last_timestamp + exchange.parse_timeframe(timeframe) * 1000

            # Feedback ao utilizador
            last_date = exchange.iso8601(last_timestamp)
            logging.info(f"A descarregar dados... Última data: {last_date}")

            # Pausa para evitar exceder os limites da API
            time.sleep(exchange.rateLimit / 1000)

        except ccxt.NetworkError as e:
            logging.error(f"Erro de rede: {e}. A tentar novamente em 30s...")
            time.sleep(30)
        except ccxt.ExchangeError as e:
            logging.error(f"Erro da exchange: {e}")
            break
        except Exception as e:
            logging.error(f"Ocorreu um erro inesperado: {e}")
            break

    if all_ohlcv:
        # Converte a lista para um DataFrame do Pandas
        df = pd.DataFrame(all_ohlcv, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
        df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')

        # Remove duplicados
        df.drop_duplicates(subset='timestamp', inplace=True)

        # Ordena por timestamp
        df.sort_values(by='timestamp', inplace=True)

        # Guarda no ficheiro CSV
        df.to_csv(output_file, index=False)
        logging.info(f"Dados históricos guardados com sucesso em '{output_file}'")
    else:
        logging.warning("Não foram descarregados dados.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Downloader de Dados Históricos para o Bot de Trading")
    parser.add_argument("--symbol", type=str, default="BTC/USDT", help="Símbolo a descarregar (ex: BTC/USDT)")
    parser.add_argument("--timeframe", type=str, default="1m", help="Timeframe dos dados (ex: 1m, 5m, 1h)")
    parser.add_argument("--start", type=str, default="2024-01-01T00:00:00Z", help="Data de início (formato ISO8601)")
    parser.add_argument("--output", type=str, default="BTC_USDT_1m_historical_data.csv", help="Ficheiro de output CSV")

    args = parser.parse_args()

    # Garante que o ficheiro de output é guardado na diretoria correta (raiz do projeto)
    output_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), args.output)

    download_historical_data(args.symbol, args.timeframe, args.start, output_path)