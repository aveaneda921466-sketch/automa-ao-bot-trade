# src/strategy/main_strategy.py

import logging
from src.regime.market_regime import MarketRegime

class MainStrategy:
    """
    Encapsula a lógica de análise de confluência e pontuação para a estratégia principal.
    Agora inclui um filtro de regime de mercado para operar de acordo com o contexto macro.
    """
    def __init__(self, config, regime_detector):
        """
        Inicializa a estratégia.

        Args:
            config (ConfigParser): Objeto de configuração.
            regime_detector (MarketRegimeDetector): Instância do detector de regime.
        """
        self.config = config
        self.regime_detector = regime_detector

        # Carrega os pesos e o limiar da configuração
        self.score_threshold = config.getint('STRATEGY', 'SCORE_THRESHOLD', fallback=4)
        self.smc_weight = config.getint('STRATEGY', 'SMC_BIAS_WEIGHT', fallback=2)
        self.cvd_weight = config.getint('STRATEGY', 'CVD_DIVERGENCE_WEIGHT', fallback=1)
        self.ob_weight = config.getint('STRATEGY', 'OB_WALL_WEIGHT', fallback=1)

    def processar_sinal(self, timestamp, smc_summary, cvd_summary, ob_summary, current_price):
        """
        Executa a lógica de pontuação com base nos dados de análise técnica,
        após aplicar o filtro de regime de mercado.
        """
        # --- 1. Filtro de Regime de Mercado ---
        regime, _, _ = self.regime_detector.get_regime(timestamp)

        if regime is None:
            logging.debug(f"Não foi possível determinar o regime de mercado para {timestamp}.")
            return None

        if regime == MarketRegime.SIDEWAYS:
            logging.debug(f"Regime lateral detectado em {timestamp}. Nenhuma operação permitida.")
            return None

        # --- 2. Determinação da Direção do Sinal (baseado em SMC) ---
        sinal_direcao = "neutro"
        if smc_summary.get('market_bias') == 'bullish':
            sinal_direcao = 'LONG'
        elif smc_summary.get('market_bias') == 'bearish':
            sinal_direcao = 'SHORT'

        if sinal_direcao == "neutro":
            return None # Sem viés do SMC, sem operação

        # --- 3. Aplicação do Filtro Direcional do Regime ---
        if regime == MarketRegime.BULL and sinal_direcao != 'LONG':
            logging.debug(f"Sinal SHORT ignorado em {timestamp} devido ao regime BULL.")
            return None

        if regime == MarketRegime.BEAR and sinal_direcao != 'SHORT':
            logging.debug(f"Sinal LONG ignorado em {timestamp} devido ao regime BEAR.")
            return None

        # --- 4. Lógica de Pontuação de Confluência (se o filtro for passado) ---
        score = 0
        if sinal_direcao == 'LONG':
            score += self.smc_weight
            if cvd_summary and cvd_summary.get('divergence') == 'bullish':
                score += self.cvd_weight
            if ob_summary and current_price:
                proximity_pct = self.config.getfloat('ORDERBOOK', 'proximity_percentage', fallback=0.005)
                if any(abs(current_price - wall['price']) / wall['price'] < proximity_pct for wall in ob_summary.get('bid_walls', [])):
                    score += self.ob_weight

        elif sinal_direcao == 'SHORT':
            score -= self.smc_weight
            if cvd_summary and cvd_summary.get('divergence') == 'bearish':
                score -= self.cvd_weight
            if ob_summary and current_price:
                proximity_pct = self.config.getfloat('ORDERBOOK', 'proximity_percentage', fallback=0.005)
                if any(abs(current_price - wall['price']) / wall['price'] < proximity_pct for wall in ob_summary.get('ask_walls', [])):
                    score -= self.ob_weight

        # --- 5. Geração de Sinal Final ---
        if score >= self.score_threshold:
            logging.info(f"Sinal de LONG gerado em {timestamp} com score {score} em regime {regime.value}.")
            return {'side': 'LONG', 'confluences': {'smc': smc_summary, 'cvd': cvd_summary, 'ob': ob_summary}}

        if score <= -self.score_threshold:
            logging.info(f"Sinal de SHORT gerado em {timestamp} com score {score} em regime {regime.value}.")
            return {'side': 'SHORT', 'confluences': {'smc': smc_summary, 'cvd': cvd_summary, 'ob': ob_summary}}

        return None
