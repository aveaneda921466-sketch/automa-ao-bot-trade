# src/strategy/main_strategy.py

import logging

class MainStrategy:
    """
    Encapsula a lógica de análise de confluência e pontuação para a estratégia principal.
    Esta classe é utilizada tanto pelo bot em tempo real como pelo backtester.
    """
    def __init__(self, config):
        self.config = config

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

        # Lógica de Pontuação de Confluência
        score = 0
        if sinal_direcao == 'LONG': score += 2
        elif sinal_direcao == 'SHORT': score -= 2

        if cvd_summary and cvd_summary.get('divergence') == 'bullish' and sinal_direcao == 'LONG':
            score += 2
        elif cvd_summary and cvd_summary.get('divergence') == 'bearish' and sinal_direcao == 'SHORT':
            score += 2

        if ob_summary and current_price:
            proximity_pct = self.config.getfloat('ORDERBOOK', 'proximity_percentage', fallback=0.005)
            if sinal_direcao == 'LONG' and any(abs(current_price - wall['price']) / wall['price'] < proximity_pct for wall in ob_summary.get('bid_walls', [])):
                score += 2
            elif sinal_direcao == 'SHORT' and any(abs(current_price - wall['price']) / wall['price'] < proximity_pct for wall in ob_summary.get('ask_walls', [])):
                score += 2

        # Geração de Sinal Final
        # O limiar de 5 é para a estratégia completa (SMC + CVD + OB)
        if score >= 5:
            return {'side': 'LONG', 'confluences': {'smc': smc_summary, 'cvd': cvd_summary, 'ob': ob_summary}}
        if score <= -5:
            return {'side': 'SHORT', 'confluences': {'smc': smc_summary, 'cvd': cvd_summary, 'ob': ob_summary}}

        return None