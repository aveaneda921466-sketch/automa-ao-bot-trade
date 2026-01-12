# smc/smc_engine.py

import pandas as pd
from scipy.signal import find_peaks
import logging

class SMCEngine:
    def __init__(self, data, config):
        self.data = data.copy()
        self.config = config
        self.lookback = config.getint('SMC', 'LOOKBACK', fallback=15)
        self.swing_points = pd.DataFrame()
        self.structure = []
        self.market_bias = 'undetermined'
        self.pois = []

    def update(self, new_candle_df):
        """Adiciona uma nova vela e recalcula a análise."""
        self.data = pd.concat([self.data, new_candle_df]).iloc[-500:] # Mantém um histórico rolante
        self.analyze()

    def analyze(self):
        """Executa a análise SMC completa nos dados atuais."""
        self.swing_points = self.detectar_swing_points()
        self.structure = self.identificar_estrutura()
        self.market_bias = self.get_market_bias()
        self.pois = self.identificar_pois()

    def detectar_swing_points(self):
        try:
            high_peaks, _ = find_peaks(self.data['high'], distance=self.lookback)
            low_valleys, _ = find_peaks(-self.data['low'], distance=self.lookback)
            swing_highs = self.data.iloc[high_peaks].assign(type='high')
            swing_lows = self.data.iloc[low_valleys].assign(type='low')
            return pd.concat([swing_highs, swing_lows]).sort_index()
        except Exception: return pd.DataFrame()

    def identificar_estrutura(self):
        if self.swing_points.empty: return []
        structure_events = []
        last_high = None
        last_low = None
        tendency = 'undetermined'

        for index, point in self.swing_points.iterrows():
            if point['type'] == 'high':
                # --- CORREÇÃO ---
                if last_high is not None and point['high'] > last_high['high']:
                    event_type = 'BOS' if tendency == 'bullish' else 'CHOCH'
                    tendency = 'bullish'
                    structure_events.append({'timestamp': index, 'type': event_type, 'direction': 'bullish', 'price': point['high']})
                last_high = point

            elif point['type'] == 'low':
                # --- CORREÇÃO ---
                if last_low is not None and point['low'] < last_low['low']:
                    event_type = 'BOS' if tendency == 'bearish' else 'CHOCH'
                    tendency = 'bearish'
                    structure_events.append({'timestamp': index, 'type': event_type, 'direction': 'bearish', 'price': point['low']})
                last_low = point

        return structure_events

    def get_market_bias(self):
        if not self.structure: return 'undetermined'
        return self.structure[-1]['direction']

    def identificar_pois(self):
        # (código restante sem alterações)
        pois = []
        bullish_ob = self.data[(self.data['close'] > self.data['open']) & (self.data['close'].shift(1) < self.data['open'].shift(1))]
        for i, c in bullish_ob.iterrows(): pois.append({'timestamp': i, 'type': 'Order Block', 'direction': 'bullish', 'top': c['open'], 'bottom': c['close']})
        bearish_ob = self.data[(self.data['close'] < self.data['open']) & (self.data['close'].shift(1) > self.data['open'].shift(1))]
        for i, c in bearish_ob.iterrows(): pois.append({'timestamp': i, 'type': 'Order Block', 'direction': 'bearish', 'top': c['open'], 'bottom': c['close']})
        highs = self.swing_points[self.swing_points['type'] == 'high']
        for i in range(len(highs) - 1):
            if abs(highs.iloc[i]['high'] - highs.iloc[i+1]['high']) / highs.iloc[i]['high'] < 0.001:
                pois.append({'timestamp': highs.index[i+1], 'type': 'Liquidity Pool', 'direction': 'bullish_target', 'level': max(highs.iloc[i]['high'], highs.iloc[i+1]['high'])})
        lows = self.swing_points[self.swing_points['type'] == 'low']
        for i in range(len(lows) - 1):
            if abs(lows.iloc[i]['low'] - lows.iloc[i+1]['low']) / lows.iloc[i]['low'] < 0.001:
                pois.append({'timestamp': lows.index[i+1], 'type': 'Liquidity Pool', 'direction': 'bearish_target', 'level': min(lows.iloc[i]['low'], lows.iloc[i+1]['low'])})
        return pois

    def get_analysis_summary(self):
        """Retorna um resumo completo da análise SMC."""
        last_swing_high = None
        last_swing_low = None

        if not self.swing_points.empty:
            highs = self.swing_points[self.swing_points['type'] == 'high']
            lows = self.swing_points[self.swing_points['type'] == 'low']
            if not highs.empty:
                last_swing_high = highs.iloc[-1]['high']
            if not lows.empty:
                last_swing_low = lows.iloc[-1]['low']

        return {
            "market_bias": self.market_bias,
            "last_structure_event": self.structure[-1] if self.structure else None,
            "points_of_interest": self.pois,
            "last_swing_high": last_swing_high,
            "last_swing_low": last_swing_low
        }