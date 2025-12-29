# core/risk_manager.py

import pandas_ta as ta
import logging
from datetime import datetime
import pandas as pd

class RiskManager:
    def __init__(self, config, state_manager, symbol_managers=None):
        self.config = config
        self.state_manager = state_manager
        self.symbol_managers = symbol_managers

        self.initial_capital = config.getfloat('TRADING', 'CAPITAL_INICIAL')
        self.risk_per_trade_pct = config.getfloat('TRADING', 'RISCO_POR_TRADE_PCT') / 100

        # --- Parâmetros de Risco Global ---
        self.max_concurrent_trades = config.getint('RISK', 'MAX_CONCURRENT_TRADES', fallback=5)
        self.max_daily_loss_pct = config.getfloat('RISK', 'MAX_DAILY_LOSS_PCT', fallback=2.0) / 100

        # --- Parâmetros do Filtro de Correlação ---
        self.correlation_filter_enabled = config.getboolean('RISK', 'ENABLE_CORRELATION_FILTER', fallback=False)
        self.correlation_threshold = config.getfloat('RISK', 'CORRELATION_THRESHOLD', fallback=0.8)
        self.correlation_period = config.getint('RISK', 'CORRELATION_PERIOD', fallback=100)

        self.atr_periodo = config.getint('TRADING', 'ATR_PERIODO', fallback=14)
        self.atr_multiplicador = 2.0

        self.active_positions_risk = {}

    def _check_correlation(self, new_symbol):
        """Calcula a correlação entre o novo símbolo e as posições ativas."""
        if not self.active_positions_risk:
            return True # Sem posições, sem correlação para verificar

        if new_symbol not in self.symbol_managers:
            logging.warning(f"RiskManager: Gestor de símbolo para {new_symbol} não encontrado.")
            return False

        new_symbol_data = self.symbol_managers[new_symbol].get_historical_data()
        if new_symbol_data.empty or len(new_symbol_data) < self.correlation_period:
            logging.warning(f"Filtro de Correlação: Dados insuficientes para {new_symbol}.")
            return True # Não bloquear se não houver dados suficientes

        new_symbol_closes = new_symbol_data['close'].tail(self.correlation_period)

        for active_symbol in self.active_positions_risk.keys():
            if active_symbol == new_symbol: continue

            active_symbol_data = self.symbol_managers[active_symbol].get_historical_data()
            if active_symbol_data.empty or len(active_symbol_data) < self.correlation_period:
                continue # Pula este par se os dados do ativo existente forem insuficientes

            active_symbol_closes = active_symbol_data['close'].tail(self.correlation_period)

            # Combina os preços de fecho para alinhamento e cálculo
            combined_df = pd.concat([new_symbol_closes, active_symbol_closes], axis=1, keys=[new_symbol, active_symbol])
            combined_df.dropna(inplace=True)

            if len(combined_df) < 20: # Garante um número mínimo de pontos de dados para um cálculo fiável
                continue

            correlation = combined_df[new_symbol].corr(combined_df[active_symbol])

            if abs(correlation) > self.correlation_threshold:
                logging.warning(f"FILTRO DE CORRELAÇÃO: Trade para {new_symbol} bloqueado devido a alta correlação ({correlation:.2f}) com a posição ativa em {active_symbol}.")
                return False

        return True


    async def pode_abrir_nova_posicao(self, symbol):
        """
        Verifica se uma nova posição pode ser aberta, considerando o número de trades,
        o circuit breaker de perda diária e o filtro de correlação.
        """
        # 1. Verifica o limite de trades concorrentes
        if len(self.active_positions_risk) >= self.max_concurrent_trades:
            logging.info(f"Trade bloqueado: Limite de trades concorrentes ({self.max_concurrent_trades}) atingido.")
            return False

        # 2. Verifica o Circuit Breaker de Perda Diária
        daily_pnl = self.state_manager.get_daily_pnl()
        max_loss_amount = self.initial_capital * self.max_daily_loss_pct

        if daily_pnl is not None and daily_pnl < 0 and abs(daily_pnl) >= max_loss_amount:
            logging.warning(f"CIRCUIT BREAKER ATIVADO: Perda diária ({daily_pnl:.2f}) excedeu o limite de {max_loss_amount:.2f}.")
            return False

        # 3. Verifica o Filtro de Correlação
        if self.correlation_filter_enabled:
            if not self._check_correlation(symbol):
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