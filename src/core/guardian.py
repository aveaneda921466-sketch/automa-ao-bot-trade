# src/core/guardian.py

import logging
from datetime import datetime, timedelta
from collections import deque
import json

class Guardian:
    """
    Uma camada de segurança secundária para o bot de trading.
    Monitoriza o desempenho em tempo real e pode desativar temporariamente
    as operações se forem detetadas condições anormais, como perdas rápidas
    ou sequências de trades perdedores.
    """

    # Enum para os estados do sistema
    OPERACIONAL = "OPERACIONAL"
    EM_COOLDOWN = "EM_COOLDOWN"

    def __init__(self, config, state_manager=None):
        self.state_manager = state_manager
        self.enabled = config.getboolean('GUARDIAN', 'ENABLED', fallback=False)
        if not self.enabled:
            logging.info("Guardian está desativado. Nenhuma verificação de segurança secundária será realizada.")
            return

        self.initial_capital = config.getfloat('TRADING', 'CAPITAL_INICIAL')

        # Configurações do gatilho de janela de tempo
        self.time_window_enabled = config.getboolean('GUARDIAN', 'TIME_WINDOW_ENABLED', fallback=True)
        self.time_window_minutes = config.getint('GUARDIAN', 'TIME_WINDOW_MINUTES', fallback=60)
        self.time_window_loss_threshold = self.initial_capital * (config.getfloat('GUARDIAN', 'TIME_WINDOW_LOSS_PCT', fallback=1.0) / 100)

        # Configurações do gatilho de perdas consecutivas
        self.consecutive_losses_enabled = config.getboolean('GUARDIAN', 'CONSECUTIVE_LOSSES_ENABLED', fallback=True)
        self.consecutive_losses_threshold = config.getint('GUARDIAN', 'CONSECUTIVE_LOSSES_THRESHOLD', fallback=3)

        # Configurações do Cooldown
        self.cooldown_minutes = config.getint('GUARDIAN', 'COOLDOWN_MINUTES', fallback=120)

        # Estado interno
        self.status = self.OPERACIONAL
        self.cooldown_end_time = None
        self.consecutive_losses = 0
        self.trade_history = deque() # Armazena (timestamp, pnl)

        logging.info("Guardian ativado. Monitorizando o desempenho do trading.")
        logging.info(f" -> Gatilho de Janela de Tempo: Perda > {self.time_window_loss_threshold:.2f} USD em {self.time_window_minutes} min.")
        logging.info(f" -> Gatilho de Perdas Consecutivas: {self.consecutive_losses_threshold} trades.")
        logging.info(f" -> Duração do Cooldown: {self.cooldown_minutes} min.")

    def pode_operar(self):
        """Verifica se o bot tem permissão para abrir novas posições."""
        if not self.enabled:
            return True

        if self.status == self.EM_COOLDOWN:
            if datetime.utcnow() > self.cooldown_end_time:
                self._reset_cooldown()
                return True
            return False

        return True

    def record_trade(self, pnl):
        """
        Regista o resultado de um trade e verifica se algum gatilho
        de segurança foi ativado.
        """
        if not self.enabled:
            return

        now = datetime.utcnow()
        self.trade_history.append((now, pnl))

        if pnl <= 0:
            self.consecutive_losses += 1
        else:
            self.consecutive_losses = 0 # Reset se o trade for lucrativo

        self._check_triggers()

    def _check_triggers(self):
        """Verifica todos os gatilhos de segurança."""
        if self.time_window_enabled and self._check_time_window_loss():
            self._activate_cooldown("Gatilho de janela de tempo ativado.")
            return

        if self.consecutive_losses_enabled and self.consecutive_losses >= self.consecutive_losses_threshold:
            self._activate_cooldown("Gatilho de perdas consecutivas ativado.")
            return

    def _check_time_window_loss(self):
        """
        Verifica se a perda acumulada dentro da janela de tempo configurada
        excede o limiar.
        """
        window_start_time = datetime.utcnow() - timedelta(minutes=self.time_window_minutes)

        # Remove trades antigos da deque
        while self.trade_history and self.trade_history[0][0] < window_start_time:
            self.trade_history.popleft()

        # Calcula o P&L da janela atual
        pnl_in_window = sum(pnl for _, pnl in self.trade_history)

        if pnl_in_window < 0 and abs(pnl_in_window) >= self.time_window_loss_threshold:
            logging.warning(f"GUARDIAN: Perda de {pnl_in_window:.2f} USD na janela de {self.time_window_minutes} min excedeu o limiar de {self.time_window_loss_threshold:.2f} USD.")
            return True

        return False

    def _activate_cooldown(self, reason):
        """Ativa o estado de cooldown."""
        logging.critical(f"GUARDIAN: {reason} O sistema de trading entrará em modo de cooldown por {self.cooldown_minutes} minutos.")
        self.status = self.EM_COOLDOWN
        self.cooldown_end_time = datetime.utcnow() + timedelta(minutes=self.cooldown_minutes)
        self.update_status_in_state()

    def _reset_cooldown(self):
        """Reseta o estado de cooldown e as métricas de segurança."""
        logging.info("GUARDIAN: Período de cooldown terminado. O sistema de trading está operacional novamente.")
        self.status = self.OPERACIONAL
        self.cooldown_end_time = None
        self.consecutive_losses = 0
        self.trade_history.clear()
        self.update_status_in_state()

    def update_status_in_state(self):
        """Atualiza o estado do Guardian no Redis."""
        if not self.enabled or not self.state_manager or not self.state_manager.is_connected():
            return

        status_data = self.get_status()
        self.state_manager.set_key("guardian_status", json.dumps(status_data))

    def get_status(self):
        """Retorna o estado atual do Guardian para a API."""
        if not self.enabled:
            return {
                "status": "DESATIVADO"
            }

        status_info = {
            "status": self.status,
            "consecutive_losses": self.consecutive_losses,
            "cooldown_end_time": self.cooldown_end_time.isoformat() if self.cooldown_end_time else None
        }

        # Adiciona info da janela de tempo
        window_start_time = datetime.utcnow() - timedelta(minutes=self.time_window_minutes)
        pnl_in_window = sum(pnl for ts, pnl in self.trade_history if ts >= window_start_time)
        status_info["time_window_pnl"] = f"{pnl_in_window:.2f}"

        return status_info
