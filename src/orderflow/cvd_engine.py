# src/orderflow/cvd_engine.py

import pandas as pd
import numpy as np

class CVDEngine:
    """
    Calcula o Cumulative Volume Delta (CVD) para dados históricos de backtesting.
    """
    def __init__(self, historical_data, config):
        self.data = historical_data.copy()
        self.config = config
        self.lookback = config.getint('ORDERFLOW', 'CVD_LOOKBACK', fallback=15)
        self.cvd = pd.Series(dtype=float)
        self.bias = "NEUTRAL"

    def update(self, new_candle_df):
        """Adiciona uma nova vela e recalcula a análise."""
        self.data = pd.concat([self.data, new_candle_df]).iloc[-500:] # Mantém um histórico rolante
        self.analyze()

    def analyze(self):
        """Executa a análise CVD completa nos dados atuais."""
        if len(self.data) < self.lookback:
            self.cvd = pd.Series(dtype=float)
            self.bias = "NEUTRAL"
            return

        close_diff = self.data['close'].diff()
        delta = self.data['volume'] * np.sign(close_diff)
        delta.iloc[0] = 0
        self.cvd = delta.cumsum()

        last_values = self.cvd.iloc[-self.lookback:]

        x = np.arange(len(last_values))
        y = last_values.values
        slope = np.polyfit(x, y, 1)[0]

        if slope > 0.1: # Adicionado um pequeno limiar para evitar ruído
            self.bias = "BULLISH"
        elif slope < -0.1:
            self.bias = "BEARISH"
        else:
            self.bias = "NEUTRAL"

    def get_analysis_summary(self):
        """
        Retorna o resumo da análise já calculada.
        """
        return {
            "cvd": self.cvd.iloc[-1] if not self.cvd.empty else 0,
            "bias": self.bias
        }