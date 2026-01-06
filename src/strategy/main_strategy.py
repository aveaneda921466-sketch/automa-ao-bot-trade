# src/strategy/main_strategy.py

import logging

class MainStrategy:
    """
    Encapsula a lógica de análise de confluência e pontuação para a estratégia principal.
    Esta classe é utilizada tanto pelo bot em tempo real como pelo backtester.
    """
    def __init__(self, config):
        self.config = config
        # Carrega os pesos e o limiar da configuração
        self.score_threshold = config.getint('STRATEGY', 'SCORE_THRESHOLD', fallback=4)
        self.smc_weight = config.getint('STRATEGY', 'SMC_BIAS_WEIGHT', fallback=2)
        self.cvd_weight = config.getint('STRATEGY', 'CVD_DIVERGENCE_WEIGHT', fallback=1)
        self.ob_weight = config.getint('STRATEGY', 'OB_WALL_WEIGHT', fallback=1)

    def processar_sinal(self, smc_summary, cvd_summary, ob_summary, current_price):
        """
        Executa a lógica de pontuação com base nos dados de análise técnica.
        O filtro macro (ETF) é aplicado pelo Orchestrator.
        """
        sinal_direcao = "neutro"
        if smc_summary.get('market_bias') == 'bullish':
            sinal_direcao = 'LONG'
        elif smc_summary.get('market_bias') == 'bearish':
            sinal_direcao = 'SHORT'

        # Lógica de Pontuação de Confluência Ponderada
        score = 0
        if sinal_direcao == 'LONG': score += self.smc_weight
        elif sinal_direcao == 'SHORT': score -= self.smc_weight

        if cvd_summary and cvd_summary.get('divergence') == 'bullish' and sinal_direcao == 'LONG':
            score += self.cvd_weight
        elif cvd_summary and cvd_summary.get('divergence') == 'bearish' and sinal_direcao == 'SHORT':
            score += self.cvd_weight # A lógica é aditiva para o SHORT, o sinal negativo vem do SMC

        if ob_summary and current_price:
            proximity_pct = self.config.getfloat('ORDERBOOK', 'proximity_percentage', fallback=0.005)
            if sinal_direcao == 'LONG' and any(abs(current_price - wall['price']) / wall['price'] < proximity_pct for wall in ob_summary.get('bid_walls', [])):
                score += self.ob_weight
            elif sinal_direcao == 'SHORT' and any(abs(current_price - wall['price']) / wall['price'] < proximity_pct for wall in ob_summary.get('ask_walls', [])):
                score += self.ob_weight # A lógica é aditiva para o SHORT, o sinal negativo vem do SMC

        # Geração de Sinal Final com base no limiar configurável
        if score >= self.score_threshold:
            return {'side': 'LONG', 'confluences': {'smc': smc_summary, 'cvd': cvd_summary, 'ob': ob_summary}}
        if score <= -self.score_threshold:
            return {'side': 'SHORT', 'confluences': {'smc': smc_summary, 'cvd': cvd_summary, 'ob': ob_summary}}

        return None