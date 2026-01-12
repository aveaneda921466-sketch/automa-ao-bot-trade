# generate_test_data.py

import pandas as pd
import numpy as np
import logging

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

def generate_synthetic_data(start_date, end_date, timeframe_minutes=1, initial_price=50000):
    """
    Gera dados sintéticos de OHLCV para um período de tempo.
    """
    logging.info(f"A gerar dados sintéticos de {start_date} a {end_date}...")

    # Cria o range de datas
    timestamps = pd.to_datetime(pd.date_range(start=start_date, end=end_date, freq=f'{timeframe_minutes}T'))

    # Cria o DataFrame
    data_len = len(timestamps)
    df = pd.DataFrame(index=timestamps)
    df['timestamp'] = df.index

    # Gera movimentos de preço com um random walk
    price_movements = np.random.randn(data_len) * 0.0005 # Movimentos pequenos
    price = initial_price * (1 + price_movements).cumprod()

    # Gera dados de OHLCV
    df['open'] = price
    df['high'] = df['open'] + np.random.uniform(0, 0.001, data_len) * price
    df['low'] = df['open'] - np.random.uniform(0, 0.001, data_len) * price
    df['close'] = (df['open'] + df['high'] + df['low']) / 3 # Média simples
    df['volume'] = np.random.uniform(1, 100, data_len)

    # Garante que low <= open/close <= high
    df['high'] = df[['high', 'open', 'close']].max(axis=1)
    df['low'] = df[['low', 'open', 'close']].min(axis=1)

    logging.info(f"{data_len} velas sintéticas geradas com sucesso.")
    return df[['timestamp', 'open', 'high', 'low', 'close', 'volume']]

def main():
    """
    Ponto de entrada do script.
    """
    start_date = "2023-01-01 00:00:00"
    end_date = "2023-01-31 00:00:00" # 30 dias de dados
    output_filename = "BTC_USDT_1m_historical_data_30d.csv"

    data = generate_synthetic_data(start_date, end_date)

    try:
        data.to_csv(output_filename, index=False)
        logging.info(f"Dados guardados com sucesso em '{output_filename}'.")
    except Exception as e:
        logging.error(f"Erro ao guardar os dados: {e}")

if __name__ == '__main__':
    main()
