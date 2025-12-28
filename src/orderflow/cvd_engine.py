# src/orderflow/cvd_engine.py

import pandas as pd
import numpy as np

class CVDEngine:
    """
    Calcula o Cumulative Volume Delta (CVD) para dados históricos de backtesting.
    """

    def __init__(self, historical_data, config):
        """
        Inicializa o motor de CVD.

        Args:
            historical_data (pd.DataFrame): DataFrame contendo os dados OHLCV.
            config (ConfigParser): Objeto de configuração.
        """
        self.historical_data = historical_data
        self.lookback = config.getint('ORDERFLOW', 'CVD_LOOKBACK', fallback=15)

    def _calculate_delta(self):
        """
        Calcula o delta de volume para cada vela.
        Uma aproximação comum para dados OHLC é assumir que o volume é
        distribuído com base no movimento do preço.
        """
        close_diff = self.historical_data['close'].diff()

        # O delta é positivo se o fecho for superior, negativo se for inferior.
        delta = self.historical_data['volume'] * np.sign(close_diff)

        # Preenche o primeiro valor NaN com 0
        delta.iloc[0] = 0
        return delta

    def get_analysis_summary(self):
        """
        Calcula o CVD e determina o momentum com base no lookback.

        Returns:
            dict: Um dicionário contendo o valor do CVD e o bias (BULLISH/BEARISH).
        """
        if len(self.historical_data) < self.lookback:
            return {"cvd": 0, "bias": "NEUTRAL"}

        delta = self._calculate_delta()
        cvd = delta.cumsum()

        # Analisa a inclinação (slope) da linha de CVD no período de lookback
        last_values = cvd.iloc[-self.lookback:]

        # Regressão linear simples para determinar a tendência
        x = np.arange(len(last_values))
        y = last_values.values
        slope = np.polyfit(x, y, 1)[0]

        bias = "NEUTRAL"
        if slope > 0:
            bias = "BULLISH"
        elif slope < 0:
            bias = "BEARISH"

        return {
            "cvd": cvd.iloc[-1],
            "bias": bias
        }