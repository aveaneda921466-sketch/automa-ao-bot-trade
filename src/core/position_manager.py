# core/position_manager.py

import asyncio
import logging
from src.smc.smc_engine import SMCEngine

class PositionManager:
    """
     gere uma única posição aberta, aplicando lógicas como o trailing stop estrutural.
    """
    def __init__(self, trade, symbol_manager, executor, config):
        self.trade = trade  # O objeto de trade/ordem do executor
        self.symbol = trade['symbol']
        self.side = trade['side']
        self.symbol_manager = symbol_manager
        self.executor = executor
        self.config = config

        # A ordem de SL agora é um objeto separado
        self.sl_order = trade.get('stop_loss_order')
        self.current_stop_loss = self.sl_order['price'] if self.sl_order else None

        self._is_running = False
        self._task = None

        logging.info(f"PositionManager inicializado para {self.symbol} ({self.side}) com SL inicial em {self.current_stop_loss}")

    async def _monitor_position(self):
        """
        O ciclo principal que é executado para cada nova vela, verificando se o SL deve ser movido.
        """
        # Nota: Uma implementação mais robusta subscreveria a um evento de "nova vela"
        # Para simplificar, usamos um loop com um sleep que corresponde ao timeframe.
        timeframe_seconds = 60 # Assumindo 1m, para ser melhorado depois

        while self._is_running:
            try:
                await self._check_and_update_sl()
                await asyncio.sleep(timeframe_seconds)
            except asyncio.CancelledError:
                logging.info(f"Monitorização da posição para {self.symbol} cancelada.")
                break
            except Exception as e:
                logging.error(f"Erro na monitorização da posição para {self.symbol}: {e}")
                await asyncio.sleep(timeframe_seconds) # Evita um loop de falha rápida

    async def _check_and_update_sl(self):
        """
        A lógica principal para o trailing stop estrutural.
        """
        # 1. Obtém a análise SMC mais recente
        smc_analysis = self.symbol_manager.get_latest_smc_analysis()
        if not smc_analysis:
            return

        last_swing_low = smc_analysis.get('last_swing_low')
        last_swing_high = smc_analysis.get('last_swing_high')
        new_sl = None

        # 2. Lógica para posições LONG
        if self.side == 'LONG' and last_swing_low:
            # Se o novo swing low estiver acima do nosso SL atual, movemos o SL para cima
            if last_swing_low > self.current_stop_loss:
                logging.info(f"[{self.symbol}] TRAILING STOP: Novo swing low ({last_swing_low}) detetado acima do SL atual ({self.current_stop_loss}).")
                new_sl = last_swing_low

        # 3. Lógica para posições SHORT
        elif self.side == 'SHORT' and last_swing_high:
            # Se o novo swing high estiver abaixo do nosso SL atual, movemos o SL para baixo
            if last_swing_high < self.current_stop_loss:
                logging.info(f"[{self.symbol}] TRAILING STOP: Novo swing high ({last_swing_high}) detetado abaixo do SL atual ({self.current_stop_loss}).")
                new_sl = last_swing_high

        # 4. Se um novo SL foi determinado, atualiza a ordem
        if new_sl and self.sl_order:
            new_sl_order = await self.executor.update_stop_loss(
                self.sl_order['id'], self.symbol, new_sl
            )
            if new_sl_order:
                logging.info(f"[{self.symbol}] SL atualizado com sucesso para {new_sl}")
                self.sl_order = new_sl_order
                self.current_stop_loss = new_sl
            else:
                logging.warning(f"[{self.symbol}] Falha ao atualizar o SL para {new_sl}")

    async def start(self):
        """Inicia a monitorização da posição em segundo plano."""
        if not self._is_running:
            self._is_running = True
            self._task = asyncio.create_task(self._monitor_position())
            logging.info(f"A monitorizar a posição para {self.symbol}.")

    def stop(self):
        """Para a monitorização da posição."""
        if self._is_running:
            self._is_running = False
            if self._task:
                self._task.cancel()
            logging.info(f"Monitorização da posição para {self.symbol} parada.")

    def is_running(self):
        return self._is_running and self._task and not self._task.done()