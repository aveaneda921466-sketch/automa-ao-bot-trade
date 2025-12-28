# core/risk_manager.py

import pandas_ta as ta
import logging
from datetime import datetime

class RiskManager:
    def __init__(self, config, state_manager):
        self.config = config
        self.state_manager = state_manager

        self.initial_capital = config.getfloat('TRADING', 'CAPITAL_INICIAL')
        self.risk_per_trade_pct = config.getfloat('TRADING', 'RISCO_POR_TRADE_PCT') / 100

        # --- Parâmetros de Risco Global ---
        self.max_concurrent_trades = config.getint('RISK', 'MAX_CONCURRENT_TRADES', fallback=5)
        self.max_daily_loss_pct = config.getfloat('RISK', 'MAX_DAILY_LOSS_PCT', fallback=2.0) / 100

        self.atr_periodo = config.getint('TRADING', 'ATR_PERIODO', fallback=14)
        self.atr_multiplicador = 2.0

        self.active_positions_risk = {}

    async def pode_abrir_nova_posicao(self):
        """
        Verifica se uma nova posição pode ser aberta, considerando o número de trades
        e o circuit breaker de perda diária.
        """
        # 1. Verifica o limite de trades concorrentes
        if len(self.active_positions_risk) >= self.max_concurrent_trades:
            return False

        # 2. Verifica o Circuit Breaker de Perda Diária
        daily_pnl = self.state_manager.get_daily_pnl()
        max_loss_amount = self.initial_capital * self.max_daily_loss_pct

        # O P&L é negativo para perdas
        if daily_pnl < 0 and abs(daily_pnl) >= max_loss_amount:
            logging.warning(f"CIRCUIT BREAKER ATIVADO: Perda diária ({daily_pnl:.2f}) excedeu o limite de {max_loss_amount:.2f}.")
            return False

        return True

    def update_daily_pnl(self, pnl_change):
        """Atualiza o P&L diário no Redis."""
        self.state_manager.update_daily_pnl(pnl_change)

    # --- Métodos existentes (com pequenas adaptações) ---

    def calcular_risco_do_trade(self):
        """Calcula o valor financeiro a arriscar num único trade."""
        return self.initial_capital * self.risk_per_trade_pct

    def registrar_novo_trade(self, symbol, valor_em_risco):
        self.active_positions_risk[symbol] = valor_em_risco

    def remover_trade_fechado(self, symbol):
        self.active_positions_risk.pop(symbol, None)

    def calcular_stop_loss_dinamico(self, data, entry_price, signal_type):
        atr = data.ta.atr(length=self.atr_periodo, append=False)
        if atr is None or atr.empty or pd.isna(atr.iloc[-1]):
             # Fallback para uma % fixa se o ATR não estiver disponível
             return entry_price * (1 - 0.01) if signal_type == 'LONG' else entry_price * (1 + 0.01)

        atr_value = atr.iloc[-1]
        if signal_type == 'LONG': return entry_price - (atr_value * self.atr_multiplicador)
        return entry_price + (atr_value * self.atr_multiplicador)

    def calcular_tamanho_posicao(self, entry_price, stop_loss, valor_em_risco):
        if entry_price is None or stop_loss is None or valor_em_risco is None: return 0.0
        risco_por_unidade = abs(entry_price - stop_loss)
        if risco_por_unidade == 0: return 0.0
        return valor_em_risco / risco_por_unidade

    # O método `validar_exposicao_global` foi removido para simplificar,
    # uma vez que o `max_daily_loss_pct` é uma forma mais robusta de controlar o risco global.