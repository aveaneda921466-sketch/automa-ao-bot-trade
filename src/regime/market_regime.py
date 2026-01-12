# src/regime/market_regime.py

import pandas as pd
import pandas_ta as ta
import numpy as np
import logging # <-- CORREÇÃO: Adicionada a importação que faltava
from enum import Enum

class MarketRegime(Enum):
    """Define os possíveis regimes de mercado."""
    BULL = "BULL"
    BEAR = "BEAR"
    SIDEWAYS = "SIDEWAYS"

class MarketRegimeDetector:
    """
    Analisa os dados de mercado para determinar o regime atual (Bull, Bear, ou Sideways).
    """
    def __init__(self, config):
        """
        Inicializa o detector de regime com parâmetros de configuração.

        Args:
            config (dict): Dicionário contendo os parâmetros da estratégia.
        """
        self.ema_period = int(config.get('macro_ema_period', 200))
        self.atr_period = int(config.get('atr_period', 14))
        self.atr_threshold_pct = float(config.get('atr_threshold_pct', 0.8))
        self.regime_data = None

    def fit(self, macro_data):
        """
        Calcula os indicadores e prepara os dados para a detecção de regime.

        Args:
            macro_data (pd.DataFrame): DataFrame contendo os dados diários (macro).
        """
        if macro_data is None or macro_data.empty:
            return

        df = macro_data.copy()

        # Calcular indicadores
        df['ema'] = ta.ema(df['close'], length=self.ema_period)
        df['atr'] = ta.atr(df['high'], df['low'], df['close'], length=self.atr_period)

        # **CORREÇÃO CRÍTICA**: Remove linhas onde os indicadores não puderam ser calculados (ex: EMA em dados curtos)
        df.dropna(inplace=True)

        if df.empty:
            # Se não há dados suficientes para calcular os indicadores, armazena um dataframe vazio
            logging.warning("Não há dados suficientes para calcular o regime de mercado (ex: período da EMA é muito longo para o dataset).")
            # Cria colunas vazias para manter a consistência da estrutura de dados
            self.regime_data = pd.DataFrame(columns=['regime', 'ema', 'atr'])
            return

        # Calcular o limiar dinâmico do ATR
        df['atr_threshold'] = df['close'] * (self.atr_threshold_pct / 100)

        # Determinar o regime para cada vela
        conditions = [
            (df['close'] > df['ema']) & (df['atr'] > df['atr_threshold']),
            (df['close'] < df['ema']) & (df['atr'] > df['atr_threshold']),
            (df['atr'] <= df['atr_threshold'])
        ]
        choices = [MarketRegime.BULL.value, MarketRegime.BEAR.value, MarketRegime.SIDEWAYS.value]

        df['regime'] = np.select(conditions, choices, default=MarketRegime.SIDEWAYS.value)

        # Garante que a coluna 'regime' seja do tipo categórico com todos os valores possíveis
        all_regimes = [r.value for r in MarketRegime]
        df['regime'] = pd.Categorical(df['regime'], categories=all_regimes, ordered=False)

        self.regime_data = df[['regime', 'ema', 'atr']].copy()

    def get_regime(self, timestamp):
        """
        Retorna o regime e os dados brutos para um determinado timestamp.
        """
        if self.regime_data is None or self.regime_data.empty:
            return None, None, None

        try:
            record = self.regime_data.asof(timestamp)
            if pd.notna(record['regime']):
                return MarketRegime(record['regime']), record['ema'], record['atr']
            return None, None, None
        except (KeyError, ValueError):
            return None, None, None
