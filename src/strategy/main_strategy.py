# src/strategy/main_strategy.py

import logging
from src.regime.market_regime import MarketRegime

class MainStrategy:
    """
    Encapsula a lógica de análise de confluência para a estratégia de tendência.
    O filtro de regime de mercado é agora recebido diretamente.
    """
    def __init__(self, config): # <-- __init__ simplificado
        self.config = config
        # self.regime_detector já não é necessário aqui

        self.score_threshold = config.getint('STRATEGY', 'SCORE_THRESHOLD', fallback=4)
        self.smc_weight = config.getint('STRATEGY', 'SMC_BIAS_WEIGHT', fallback=2)
        self.cvd_weight = config.getint('STRATEGY', 'CVD_DIVERGENCE_WEIGHT', fallback=1)
        self.ob_weight = config.getint('STRATEGY', 'OB_WALL_WEIGHT', fallback=1)

    def processar_sinal(self, timestamp, regime, smc_summary, cvd_summary, ob_summary, current_price): # <-- `regime` como argumento
        """
        Executa a lógica de pontuação após aplicar o filtro de regime.
        """
        # --- 1. Filtro de Regime de Mercado ---
        if regime is None or regime == 'N/A':
            logging.debug(f"Regime de mercado não disponível em {timestamp}.")
            return None

        if regime == MarketRegime.SIDEWAYS.value:
            return None

        # --- 2. Determinação da Direção do Sinal ---
        sinal_direcao = "neutro"
        if smc_summary.get('market_bias') == 'bullish':
            sinal_direcao = 'LONG'
        elif smc_summary.get('market_bias') == 'bearish':
            sinal_direcao = 'SHORT'

        if sinal_direcao == "neutro":
            return None

        # --- 3. Aplicação do Filtro Direcional ---
        if regime == MarketRegime.BULL.value and sinal_direcao != 'LONG':
            return None

        if regime == MarketRegime.BEAR.value and sinal_direcao != 'SHORT':
            return None

        # --- 4. Lógica de Pontuação ---
        score = 0
        if sinal_direcao == 'LONG':
            score += self.smc_weight
            # ... (lógica de pontuação existente)
        elif sinal_direcao == 'SHORT':
            score -= self.smc_weight
            # ... (lógica de pontuação existente)

        # --- 5. Geração de Sinal Final ---
        if score >= self.score_threshold:
            return {'side': 'LONG', 'confluences': {}}

        if score <= -self.score_threshold:
            return {'side': 'SHORT', 'confluences': {}}

        return None
