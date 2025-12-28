# src/institutional/etf_flow_simulator.py

import pandas as pd

class ETFFlowSimulator:
    """
    Simula o bias do fluxo de ETFs para fins de backtesting, utilizando
    uma média móvel de volume como proxy para o interesse institucional.
    """

    def __init__(self, config):
        """
        Inicializa o simulador de fluxo de ETF.

        Args:
            config (ConfigParser): Objeto de configuração.
        """
        self.lookback_days = config.getint('ETF', 'LOOKBACK_DAYS', fallback=5)
        self.positive_threshold_pct = 1.2 # Volume 20% acima da média
        self.negative_threshold_pct = 0.8 # Volume 20% abaixo da média

    def get_market_bias(self, current_date, historical_data):
        """
        Determina o bias do mercado com base no volume recente.

        Args:
            current_date (datetime.date): A data atual na simulação.
            historical_data (pd.DataFrame): O dataframe completo de dados históricos
                                            para calcular a média.

        Returns:
            str: "BULLISH", "BEARISH", ou "NEUTRAL"
        """
        # Filtra os dados até à data atual para calcular a média móvel
        relevant_data = historical_data.loc[historical_data.index.date < current_date]

        if len(relevant_data) < self.lookback_days:
            return "NEUTRAL"

        # Calcula a média móvel simples do volume
        sma_volume = relevant_data['volume'].rolling(window=self.lookback_days).mean()

        if sma_volume.empty or pd.isna(sma_volume.iloc[-1]):
            return "NEUTRAL"

        last_volume = relevant_data['volume'].iloc[-1]
        avg_volume = sma_volume.iloc[-1]

        if last_volume > avg_volume * self.positive_threshold_pct:
            return "BULLISH"
        elif last_volume < avg_volume * self.negative_threshold_pct:
            return "BEARISH"
        else:
            return "NEUTRAL"