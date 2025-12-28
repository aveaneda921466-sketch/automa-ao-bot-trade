# core/market_data_service.py

import asyncio
import logging
from src.data.okx_ws import OKXWebSocket
import ccxt.async_support as ccxt

class MarketDataService:
    def __init__(self, symbols, timeframe, ws_channels=['trades', 'books5']):
        self.symbols = symbols
        self.timeframe = timeframe
        self.ws_channels = ws_channels

        self.candle_exchange = ccxt.okx()
        self.candle_listeners = []

        # --- Um WebSocket multi-canal por símbolo ---
        self.ws_clients = {s: OKXWebSocket(s, self.ws_channels) for s in self.symbols}

        # --- Dicionários de filas para fácil acesso ---
        self.trade_queues = {s: self.ws_clients[s].queues.get('trades') for s in self.symbols}
        self.orderbook_queues = {s: self.ws_clients[s].queues.get('books5') for s in self.symbols}

        self._running = False

    def add_candle_listener(self, listener_callback):
        self.candle_listeners.append(listener_callback)

    async def _candle_feed_loop(self):
        while self._running:
            try:
                symbol, _, ohlcv = await self.candle_exchange.watch_ohlcv_for_symbols(self.symbols, self.timeframe)
                for listener in self.candle_listeners:
                    await listener(symbol, ohlcv)
            except Exception as e:
                logging.error(f"Erro no feed de velas: {e}")
                await asyncio.sleep(5)

    async def start(self):
        if self._running: return
        self._running = True
        logging.info("A iniciar MarketDataService para %s com os canais %s", self.symbols, self.ws_channels)

        self.candle_task = asyncio.create_task(self._candle_feed_loop())
        self.ws_tasks = [asyncio.create_task(ws.run()) for ws in self.ws_clients.values()]

        logging.info("MarketDataService iniciado.")

    async def stop(self):
        if not self._running: return
        self._running = False

        for ws in self.ws_clients.values(): ws.stop()
        for task in self.ws_tasks: task.cancel()

        await self.candle_exchange.close()
        if self.candle_task: self.candle_task.cancel()

        logging.info("MarketDataService parado.")