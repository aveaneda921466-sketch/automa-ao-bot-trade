# exchange/okx_executor.py

import ccxt.async_support as ccxt
import logging
import asyncio

class OKXExecutor:
    """
    Executor de ordens real para a OKX, com gestão de ciclo de vida
    explícita (start/stop) e verificações de segurança.
    """
    def __init__(self, config, on_close_callback=None):
        self.config = config
        self.is_testnet = config.getboolean('TRADING', 'USE_TESTNET', fallback=True)
        self.exchange = self._setup_exchange()

        self.max_spread_pct = config.getfloat('RISK', 'MAX_SPREAD_PCT', fallback=0.1)
        self.on_close_callback = on_close_callback

        self.active_positions = {}
        self._monitoring_task = None
        self._running = False

    async def start(self):
        """Inicia o loop de monitorização em segundo plano."""
        if not self._running:
            self._running = True
            self._monitoring_task = asyncio.create_task(self._watch_orders_loop())

    def _setup_exchange(self):
        """Configura a instância do CCXT para a OKX."""
        api_key = self.config.get('OKX', 'API_KEY')
        api_secret = self.config.get('OKX', 'API_SECRET')
        api_password = self.config.get('OKX', 'PASSWORD')
        if not all([api_key, api_secret, api_password]):
            raise ValueError("As credenciais da OKX não estão definidas no config.ini")

        exchange = ccxt.okx({
            'apiKey': api_key, 'secret': api_secret, 'password': api_password,
            'options': {'defaultType': 'swap'}
        })
        if self.is_testnet:
            exchange.set_sandbox_mode(True)
            logging.warning("--- EXECUTOR OKX EM MODO TESTNET ---")
        return exchange

    async def criar_ordem_mercado(self, symbol, side, amount):
        """Cria uma ordem a mercado, verificando o spread antes de enviar."""
        try:
            ticker = await self.exchange.fetch_ticker(symbol)
            bid, ask = ticker.get('bid'), ticker.get('ask')

            if bid is None or ask is None or ask == 0:
                logging.error(f"Não foi possível obter o bid/ask para {symbol}. Ordem abortada.")
                return None

            spread_pct = ((ask - bid) / ask) * 100
            if spread_pct > self.max_spread_pct:
                logging.warning(f"SPREAD ALTO: Spread para {symbol} é {spread_pct:.4f}%, acima do limiar de {self.max_spread_pct}%. Ordem abortada.")
                return None

            order = await self.exchange.create_order(symbol, 'market', side, amount)
            logging.info(f"Ordem a mercado criada para {symbol}. ID: {order['id']}")
            return order
        except Exception as e:
            logging.error(f"Erro ao criar ordem a mercado para {symbol}: {e}")
            return None

    async def place_stop_loss(self, symbol, side, amount, sl_price):
        """Coloca uma ordem de stop loss separada."""
        try:
            sl_side = 'sell' if side == 'buy' else 'buy'
            params = {'stopLoss': {'triggerPrice': sl_price}}
            sl_order = await self.exchange.create_order(symbol, 'market', sl_side, amount, params)
            logging.info(f"Ordem de Stop Loss para {symbol} colocada em {sl_price}. ID: {sl_order['id']}")
            return sl_order
        except Exception as e:
            logging.error(f"Erro ao colocar SL para {symbol}: {e}")
            return None

    async def place_take_profit(self, symbol, side, amount, tp_price):
        """Coloca uma ordem de take profit separada."""
        try:
            tp_side = 'sell' if side == 'buy' else 'buy'
            params = {'takeProfit': {'triggerPrice': tp_price}}
            tp_order = await self.exchange.create_order(symbol, 'market', tp_side, amount, params)
            logging.info(f"Ordem de Take Profit para {symbol} colocada em {tp_price}. ID: {tp_order['id']}")
            return tp_order
        except Exception as e:
            logging.error(f"Erro ao colocar TP para {symbol}: {e}")
            return None

    async def close_position(self, symbol):
        """Fecha uma posição em aberto a mercado, para casos de emergência."""
        try:
            position = self.active_positions.get(symbol)
            if not position:
                logging.warning(f"Tentativa de fechar uma posição para {symbol} que não está ativa.")
                return None

            side = 'sell' if position['side'] == 'long' else 'buy'
            amount = float(position['contracts'])

            order = await self.exchange.create_order(symbol, 'market', side, amount, {'reduceOnly': True})
            logging.critical(f"Posição para {symbol} fechada a mercado por segurança. ID da ordem: {order['id']}")
            return order
        except Exception as e:
            logging.error(f"ERRO CRÍTICO AO FECHAR POSIÇÃO para {symbol}: {e}")
            return None

    async def update_stop_loss(self, order_id, symbol, new_sl_price):
        """Atualiza uma ordem de stop loss (cancelando a antiga e criando uma nova)."""
        try:
            await self.exchange.cancel_order(order_id, symbol)
            position = self.active_positions.get(symbol)
            if not position:
                logging.error(f"Não foi encontrada nenhuma posição ativa para {symbol} ao atualizar o SL.")
                return None
            return await self.place_stop_loss(symbol, position['side'], position['contracts'], new_sl_price)
        except Exception as e:
            logging.error(f"Erro ao atualizar o SL para {symbol}: {e}")
            return None

    async def _watch_orders_loop(self):
        """Usa o WebSocket para monitorizar ordens (SL/TP) em tempo real."""
        logging.info("A iniciar o loop de monitorização de ORDENS da OKX...")
        while self._running:
            try:
                orders = await self.exchange.watch_orders()
                for order in orders:
                    # Focamo-nos em ordens que foram completamente preenchidas
                    if order['status'] == 'closed' and order.get('filled', 0) > 0:
                        logging.info(f"ORDEM DETETADA: ID {order['id']} para {order['symbol']} foi executada.")

                        # Calcula o PNL (simplificado, pode precisar de mais detalhes do objeto 'trade')
                        entry_price = self.active_positions.get(order['symbol'], {}).get('entryPrice', order['price'])
                        pnl = (order['price'] - entry_price) * order['filled'] if order['side'] == 'sell' else (entry_price - order['price']) * order['filled']

                        order_with_pnl = {**order, 'pnl': pnl}

                        if self.on_close_callback:
                            await self.on_close_callback(order_with_pnl)

            except asyncio.CancelledError:
                logging.info("Loop de monitorização de ordens cancelado.")
                break
            except Exception as e:
                logging.error(f"Erro no loop de monitorização de ordens: {e}. A reconectar em 10s...")
                await asyncio.sleep(10)

    async def fechar_conexao(self):
        """Para o loop de monitorização e fecha a conexão com a exchange."""
        self._running = False
        if self._monitoring_task:
            self._monitoring_task.cancel()
            await asyncio.gather(self._monitoring_task, return_exceptions=True)
        if self.exchange:
            await self.exchange.close()
        logging.info("Conexão do OKXExecutor fechada.")