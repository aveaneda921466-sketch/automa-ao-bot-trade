# core/position_manager.py

import asyncio
import logging
from src.smc.smc_engine import SMCEngine

class PositionManager:
    """
    Gere uma única posição aberta, aplicando lógicas como break-even,
    trailing stop estrutural e gestão de TPs parciais.
    """
    def __init__(self, trade, symbol_manager, executor, config):
        self.trade = trade
        self.symbol = trade['symbol']
        self.side = trade['side']
        self.symbol_manager = symbol_manager
        self.executor = executor
        self.config = config

        self.sl_order = trade.get('stop_loss_order')
        self.current_stop_loss = self.sl_order['price'] if self.sl_order else None

        self.active_tp_orders = trade.get('take_profit_orders', [])
        self.initial_position_size = float(trade.get('contracts', trade.get('amount', 0)))
        self.current_position_size = self.initial_position_size

        self.be_triggered = False
        self._is_running = False

        logging.info(f"PositionManager inicializado para {self.symbol} ({self.side}) com SL em {self.current_stop_loss} e {len(self.active_tp_orders)} alvos de TP.")

    def on_trade_closed(self, closed_order):
        """
        Callback chamado pelo Orchestrator quando uma ordem (SL ou TP) é executada.
        """
        order_id = closed_order['id']

        # Verifica se foi a ordem de Stop Loss
        if self.sl_order and order_id == self.sl_order['id']:
            logging.info(f"[{self.symbol}] Ordem de STOP LOSS executada. Posição encerrada.")
            self.stop()
            return

        # Verifica se foi uma das ordens de Take Profit
        tp_hit = next((tp for tp in self.active_tp_orders if tp['id'] == order_id), None)
        if tp_hit:
            closed_amount = float(tp_hit.get('amount', 0))
            self.current_position_size -= closed_amount
            self.active_tp_orders = [tp for tp in self.active_tp_orders if tp['id'] != order_id]

            logging.info(f"[{self.symbol}] ALVO DE TAKE PROFIT {tp_hit['price']} ATINGIDO. {closed_amount} fechados. Restam {self.current_position_size}.")

            # Se ainda houver posição em aberto, aciona o break-even
            if self.current_position_size > 0.0001: # Usar uma pequena tolerância
                if not self.be_triggered:
                    logging.info(f"[{self.symbol}] Primeiro TP atingido. A acionar o break-even.")
                    asyncio.create_task(self._update_sl_price(self.trade['entry_price']))
                    self.be_triggered = True
            else:
                logging.info(f"[{self.symbol}] Todos os alvos de TP foram atingidos. Posição totalmente encerrada.")
                self.stop()

    def on_new_candle(self, candle_data):
        """
        Método chamado pelo Orchestrator a cada nova vela para o símbolo desta posição.
        """
        if not self._is_running:
            return

        current_price = candle_data['close'].iloc[-1]

        # 1. Verifica a lógica de Break-Even
        self._check_and_update_be(current_price)

        # 2. Verifica a lógica de Trailing Stop Estrutural
        self._check_and_update_ts()

    def _check_and_update_be(self, current_price):
        """Verifica e aciona a lógica de break-even."""
        if self.be_triggered or not self.sl_order:
            return

        be_target_rr = self.config.getfloat('EXECUTION', 'BREAKEVEN_TARGET_RR', fallback=0)
        if be_target_rr <= 0:
            return

        risk_per_unit = abs(self.trade['entry_price'] - self.current_stop_loss)
        be_price_target = self.trade['entry_price'] + (risk_per_unit * be_target_rr) if self.side == 'LONG' \
                     else self.trade['entry_price'] - (risk_per_unit * be_target_rr)

        # Se o preço atual excedeu o alvo de BE
        if (self.side == 'LONG' and current_price >= be_price_target) or \
           (self.side == 'SHORT' and current_price <= be_price_target):

            # Se o SL já estiver no preço de entrada ou melhor, não faz nada
            if (self.side == 'LONG' and self.current_stop_loss >= self.trade['entry_price']) or \
               (self.side == 'SHORT' and self.current_stop_loss <= self.trade['entry_price']):
                self.be_triggered = True
                return

            logging.info(f"[{self.symbol}] ATINGIU ALVO DE BREAK-EVEN. A mover o SL para o preço de entrada ({self.trade['entry_price']}).")

            # A atualização do SL é uma operação de I/O, deve ser agendada no loop de eventos
            asyncio.create_task(self._update_sl_price(self.trade['entry_price']))
            self.be_triggered = True

    def _check_and_update_ts(self):
        """A lógica principal para o trailing stop estrutural (agora síncrona)."""
        smc_analysis = self.symbol_manager.get_latest_smc_analysis()
        if not smc_analysis:
            return

        new_sl = None
        if self.side == 'LONG' and smc_analysis.get('last_swing_low'):
            if smc_analysis['last_swing_low'] > self.current_stop_loss:
                new_sl = smc_analysis['last_swing_low']
        elif self.side == 'SHORT' and smc_analysis.get('last_swing_high'):
            if smc_analysis['last_swing_high'] < self.current_stop_loss:
                new_sl = smc_analysis['last_swing_high']

        if new_sl:
            logging.info(f"[{self.symbol}] TRAILING STOP: Novo swing point ({new_sl}) detetado. A atualizar o SL.")
            asyncio.create_task(self._update_sl_price(new_sl))

    async def _update_sl_price(self, new_price):
        """Função assíncrona para atualizar a ordem de SL."""
        if not self.sl_order: return

        new_sl_order = await self.executor.update_stop_loss(
            self.sl_order['id'], self.symbol, new_price
        )
        if new_sl_order:
            logging.info(f"[{self.symbol}] SL atualizado com sucesso para {new_price}")
            self.sl_order = new_sl_order
            self.current_stop_loss = new_price
        else:
            logging.warning(f"[{self.symbol}] Falha ao atualizar o SL para {new_price}")

    def start(self):
        """Inicia a monitorização da posição."""
        if not self._is_running:
            self._is_running = True
            logging.info(f"A monitorizar a posição para {self.symbol}.")

    def stop(self):
        """Para a monitorização da posição."""
        if self._is_running:
            self._is_running = False
            logging.info(f"Monitorização da posição para {self.symbol} parada.")

    def is_running(self):
        return self._is_running and self._task and not self._task.done()