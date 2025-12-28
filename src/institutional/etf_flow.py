# institutional/etf_flow.py

import requests
import pandas as pd
import logging
from datetime import datetime, timedelta

class ETFFlowEngine:
    """
    Analisa o fluxo de ETFs de Bitcoin para determinar um viés de mercado macro.
    Usa uma média móvel de 5 dias para suavizar os dados diários.
    """
    def __init__(self, config):
        self.finnhub_api_key = config.get('FINNHUB', 'API_KEY')
        self.positive_threshold = config.getfloat('ETF', 'POSITIVE_THRESHOLD_USD_M')
        self.negative_threshold = config.getfloat('ETF', 'NEGATIVE_THRESHOLD_USD_M')
        self.sma_period = 5

        self.cache = {
            'timestamp': None,
            'bias': 'NEUTRAL'
        }
        # Atualiza o viés apenas uma vez por dia
        self.cache_duration = timedelta(hours=24)

    def get_market_bias(self):
        """
        Busca os dados de fluxo dos principais ETFs de Bitcoin, calcula o fluxo líquido
        agregado e determina o viés do mercado. Utiliza cache.
        """
        current_time = datetime.utcnow()
        if self.cache['timestamp'] and (current_time - self.cache['timestamp']) < self.cache_duration:
            logging.debug(f"A usar o viés de ETF da cache: {self.cache['bias']}")
            return self.cache['bias']

        logging.info("A obter novos dados de fluxo de ETFs de Bitcoin para calcular o viés macro...")

        # Lista dos principais ETFs de Bitcoin Spot
        btc_etf_symbols = ['IBIT', 'FBTC', 'ARKB', 'BITB', 'BRRR', 'BTCO', 'HODL', 'EZBC']
        # O GBTC é excluído por enquanto devido aos seus fluxos de saída consistentes que podem distorcer a média.

        total_flows_df = pd.DataFrame()

        try:
            # Busca os fluxos para cada ETF e agrega-os
            for symbol in btc_etf_symbols:
                end_date = datetime.utcnow().strftime('%Y-%m-%d')
                start_date = (datetime.utcnow() - timedelta(days=30)).strftime('%Y-%m-%d')

                url = f'https://finnhub.io/api/v1/stock/etf-flows?symbol={symbol}&from={start_date}&to={end_date}&token={self.finnhub_api_key}'

                response = requests.get(url)
                response.raise_for_status()
                data = response.json().get('flowData', [])

                if data:
                    df = pd.DataFrame(data)
                    df['date'] = pd.to_datetime(df['date'])
                    df.set_index('date', inplace=True)
                    # O fluxo está em milhões, o que corresponde aos nossos limiares
                    total_flows_df[symbol] = df['netFlow']

            if total_flows_df.empty:
                logging.warning("Não foram encontrados dados de fluxo para nenhum ETF de Bitcoin.")
                return 'NEUTRAL'

            # Soma os fluxos diários de todos os ETFs
            daily_net_flow = total_flows_df.sum(axis=1)

            # Calcula a média móvel de 5 dias do fluxo líquido total
            sma_flow = daily_net_flow.rolling(window=self.sma_period).mean()

            if sma_flow.empty or pd.isna(sma_flow.iloc[-1]):
                logging.warning("Não foi possível calcular a SMA do fluxo de ETFs.")
                return 'NEUTRAL'

            last_sma_value = sma_flow.iloc[-1]

            # Determina o viés
            new_bias = 'NEUTRAL'
            if last_sma_value > self.positive_threshold:
                new_bias = 'BULLISH'
            elif last_sma_value < self.negative_threshold:
                new_bias = 'BEARISH'

            # Atualiza a cache
            self.cache['timestamp'] = current_time
            self.cache['bias'] = new_bias
            logging.info(f"Viés macro de ETF calculado: {new_bias} (SMA {self.sma_period} dias: {last_sma_value:.2f}M USD)")
            return new_bias

        except requests.exceptions.RequestException as e:
            logging.error(f"Erro de rede ao buscar dados da Finnhub: {e}")
            return 'NEUTRAL'
        except Exception as e:
            logging.error(f"Erro inesperado ao processar o fluxo de ETF: {e}", exc_info=True)
            return 'NEUTRAL'

if __name__ == '__main__':
    import sys, os
    sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')))
    from src.utils.config import load_config
    logging.basicConfig(level=logging.INFO)

    config = load_config('config.ini')
    etf_engine = ETFFlowEngine(config)

    # Primeira chamada (calcula)
    bias1 = etf_engine.get_market_bias()
    print(f"Viés 1: {bias1}")

    # Segunda chamada (deve usar a cache)
    bias2 = etf_engine.get_market_bias()
    print(f"Viés 2: {bias2}")