# data/okx_ws.py

import asyncio
import json
import logging
import websockets

class OKXWebSocket:
    """
    Gestor de conexão WebSocket para a OKX para múltiplos canais.
    """
    def __init__(self, symbol, channels):
        self.ws_url = "wss://ws.okx.com:8443/ws/v5/public"
        self.symbol = symbol.replace('/', '-')
        self.channels = channels
        # --- Um dicionário de filas, uma para cada canal ---
        self.queues = {channel: asyncio.Queue() for channel in self.channels}
        self._running = False

    async def _subscribe(self, ws):
        """Envia a mensagem de subscrição para múltiplos canais."""
        args = [{"channel": ch, "instId": self.symbol} for ch in self.channels]
        sub_message = {"op": "subscribe", "args": args}
        await ws.send(json.dumps(sub_message))
        logging.info(f"Subscrito aos canais {self.channels} para {self.symbol}")

    async def _handle_messages(self, ws):
        """Processa mensagens e distribui para a fila correta."""
        async for message in ws:
            data = json.loads(message)
            if 'event' in data: continue # Ignora eventos de erro/subscrição

            if 'arg' in data and 'channel' in data['arg']:
                channel = data['arg']['channel']
                if channel in self.queues:
                    # Coloca a mensagem completa na fila do canal correspondente
                    await self.queues[channel].put(data['data'])

    async def _ping_pong(self, ws):
        while self._running:
            await asyncio.sleep(20)
            await ws.send("ping")

    async def run(self):
        self._running = True
        while self._running:
            try:
                async with websockets.connect(self.ws_url) as ws:
                    await self._subscribe(ws)
                    consumer_task = asyncio.create_task(self._handle_messages(ws))
                    ping_task = asyncio.create_task(self._ping_pong(ws))
                    done, pending = await asyncio.wait([consumer_task, ping_task], return_when=asyncio.FIRST_COMPLETED)
                    for task in pending: task.cancel()
            except Exception as e:
                logging.warning(f"Conexão WebSocket para {self.symbol} fechada: {e}. A reconectar...")
            if self._running: await asyncio.sleep(5)

    def stop(self):
        self._running = False

if __name__ == '__main__':
    # Exemplo de uso com múltiplos canais
    async def consume_queues(queues):
        async def consume(q_name, q):
            while True:
                item = await q.get()
                print(f"**{q_name.upper()} Recebido**: {item[0]}") # Mostra o primeiro item da lista

        tasks = [consume(name, queue) for name, queue in queues.items()]
        await asyncio.gather(*tasks)

    async def main_test():
        logging.basicConfig(level=logging.INFO)
        symbol = 'BTC/USDT'
        channels = ['trades', 'books5'] # Subscreve trades e order book
        okx_ws = OKXWebSocket(symbol, channels)

        ws_task = asyncio.create_task(okx_ws.run())
        consume_task = asyncio.create_task(consume_queues(okx_ws.queues))

        await asyncio.sleep(30)
        okx_ws.stop()
        ws_task.cancel()
        consume_task.cancel()

    # asyncio.run(main_test())
    pass