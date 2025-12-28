# execution/paper_trader.py

import pandas as pd
import logging
import os
import asyncio
from datetime import datetime
import random

class PaperTrader:
    """
    Um executor de "paper trading" melhorado que simula a execução de SL/TP e
    notifica o Orchestrator através de um callback.
    """
    def __init__(self, config, on_close_callback=None):
        self.config = config
        self.log_file = "paper_trades.csv"
        self._initialize_log_file()

        self.max_spread_pct = config.getfloat('RISK', 'MAX_SPREAD_PCT', fallback=0.1)

        self.on_close_callback = on_close_callback
        self.active_positions = {} # {order_id: trade_data}
        self.current_prices = {}   # {symbol: price}

        self._monitoring_task = asyncio.create_task(self._price_monitoring_loop())

    def _initialize_log_file(self):
        if not os.path.exists(self.log_file):
            pd.DataFrame(columns=[
                'timestamp_open', 'timestamp_close', 'symbol', 'side', 'amount',
                'entry_price', 'sl_price', 'status', 'pnl'
            ]).to_csv(self.log_file, index=False)

    async def criar_ordem_mercado(self, symbol, side, amount):
        """Simula a criação de uma ordem, verificando o spread primeiro."""
        # Simula a verificação do spread
        bid = self.current_prices.get(symbol, 50000) * 0.9998
        ask = self.current_prices.get(symbol, 50000) * 1.0002
        spread_pct = ((ask - bid) / ask) * 100
        if spread_pct > self.max_spread_pct:
            logging.warning(f"[PAPER TRADE] Spread ({spread_pct:.4f}%) para {symbol} excede o limiar de {self.max_spread_pct}%. Ordem abortada (simulação).")
            # Em modo paper, não abortamos, apenas avisamos.

        # Simula um preço de entrada
        if symbol not in self.current_prices: self.current_prices[symbol] = 50000
        entry_price = self.current_prices[symbol] * (1 + random.uniform(-0.0001, 0.0001))

        order_id = f"paper_{int(datetime.utcnow().timestamp())}"

        trade_data = {
            'id': order_id,
            'timestamp_open': datetime.utcnow(),
            'symbol': symbol,
            'side': side,
            'amount': amount,
            'entry_price': entry_price,
            'stop_loss': None, # O SL será adicionado depois
            'take_profit': None
        }

        self.active_positions[order_id] = trade_data
        logging.info(f"[PAPER TRADE] Ordem {side} de {amount} {symbol} aberta em {entry_price:.2f}.")
        return trade_data

    async def place_stop_loss(self, symbol, side, amount, sl_price):
        """Associa um stop loss a uma posição de paper trading aberta recentemente."""
        # Encontra a última trade aberta para este símbolo que ainda não tem SL
        target_trade_id = None
        for order_id, trade in reversed(self.active_positions.items()):
            if trade['symbol'] == symbol and trade['stop_loss'] is None:
                target_trade_id = order_id
                break

        if target_trade_id:
            self.active_positions[target_trade_id]['stop_loss'] = sl_price
            logging.info(f"[PAPER TRADE] Stop loss de {sl_price} associado à ordem {target_trade_id}.")
            return {'id': f"sl_{target_trade_id}", 'price': sl_price}

        logging.error(f"[PAPER TRADE] Não foi encontrada nenhuma ordem aberta para {symbol} para associar o SL.")
        return None

    async def update_stop_loss(self, order_id, new_sl_price):
        """Simula a atualização do stop loss de uma ordem."""
        if order_id in self.active_positions:
            self.active_positions[order_id]['stop_loss'] = new_sl_price
            logging.info(f"[PAPER TRADE] SL para a ordem {order_id} atualizado para {new_sl_price}")
            return True
        return False

    async def _price_monitoring_loop(self):
        """
        Simula um feed de preços e verifica se as posições atingiram SL/TP.
        """
        while True:
            await asyncio.sleep(1) # Atualiza os preços a cada segundo

            for symbol in self.current_prices:
                # Simula o movimento do preço
                self.current_prices[symbol] *= (1 + random.uniform(-0.0005, 0.0005))

            # Itera sobre uma cópia para poder modificar o dicionário
            for order_id, trade in list(self.active_positions.items()):
                price = self.current_prices[trade['symbol']]
                status = None

                # Verifica o Stop Loss
                if trade['stop_loss']:
                    if trade['side'] == 'LONG' and price <= trade['stop_loss']:
                        status = 'STOP_LOSS'
                    elif trade['side'] == 'SHORT' and price >= trade['stop_loss']:
                        status = 'STOP_LOSS'

                if status:
                    self._close_position(order_id, status)

    def _close_position(self, order_id, status):
        """Fecha a posição, calcula o P&L, regista no log e chama o callback."""
        if order_id in self.active_positions:
            trade = self.active_positions.pop(order_id)

            close_price = self.current_prices[trade['symbol']]

            # Calcula o P&L
            if trade['side'] == 'LONG':
                pnl = (close_price - trade['entry_price']) * trade['amount']
            else: # SHORT
                pnl = (trade['entry_price'] - close_price) * trade['amount']

            log_entry = {
                'timestamp_open': trade['timestamp_open'],
                'timestamp_close': datetime.utcnow(),
                'symbol': trade['symbol'],
                'side': trade['side'],
                'amount': trade['amount'],
                'entry_price': trade['entry_price'],
                'sl_price': trade['stop_loss'],
                'status': status,
                'pnl': pnl
            }
            pd.DataFrame([log_entry]).to_csv(self.log_file, mode='a', header=False, index=False)
            logging.info(f"[PAPER TRADE] Posição {order_id} ({trade['symbol']}) fechada por {status} com P&L de {pnl:.2f}.")

            if self.on_close_callback:
                asyncio.create_task(self.on_close_callback(trade['symbol'], pnl))

    async def fechar_conexao(self):
        """Para o loop de monitorização (interface compatível com OKXExecutor)."""
        if self._monitoring_task:
            self._monitoring_task.cancel()
        logging.info("PaperTrader parado.")