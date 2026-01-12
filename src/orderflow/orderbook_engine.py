# orderflow/orderbook_engine.py

import logging

class OrderbookEngine:
    """
    Mantém o estado do livro de ordens e deteta anomalias como paredes de liquidez.
    """
    def __init__(self, symbol: str):
        self.symbol = symbol
        self.bids = {}  # {price: size}
        self.asks = {}  # {price: size}
        logging.info(f"OrderbookEngine inicializado para {self.symbol}")

    def update_book(self, data: list):
        """
        Atualiza o livro de ordens com novos dados (snapshots) do WebSocket.
        O canal 'books5' envia snapshots completos a cada atualização.
        """
        if not data:
            return

        book_snapshot = data[0]

        # Limpa os livros antigos e preenche com o novo snapshot
        self.bids = {float(price): float(size) for price, size, _, _ in book_snapshot['bids']}
        self.asks = {float(price): float(size) for price, size, _, _ in book_snapshot['asks']}

    def find_liquidity_walls(self, wall_threshold_usd: float):
        """
        Encontra os níveis de preço com liquidez que excedem um determinado limiar em USD.

        :param wall_threshold_usd: O valor em USD para ser considerado uma parede.
        :return: Um dicionário com as paredes de compra e venda encontradas.
        """
        bid_walls = []
        ask_walls = []

        if not self.bids or not self.asks:
            return {'bid_walls': bid_walls, 'ask_walls': ask_walls}

        # Analisa as Bids (compras)
        for price, size in self.bids.items():
            value_usd = price * size
            if value_usd >= wall_threshold_usd:
                bid_walls.append({'price': price, 'size': size, 'value_usd': value_usd})

        # Analisa as Asks (vendas)
        for price, size in self.asks.items():
            value_usd = price * size
            if value_usd >= wall_threshold_usd:
                ask_walls.append({'price': price, 'size': size, 'value_usd': value_usd})

        # Ordena por valor para que a parede mais forte fique em primeiro
        bid_walls.sort(key=lambda x: x['value_usd'], reverse=True)
        ask_walls.sort(key=lambda x: x['value_usd'], reverse=True)

        return {'bid_walls': bid_walls, 'ask_walls': ask_walls}

if __name__ == '__main__':
    # Exemplo de uso e teste rápido
    logging.basicConfig(level=logging.INFO)

    engine = OrderbookEngine('BTC/USDT')

    # Dados de exemplo do WebSocket da OKX para o canal 'books5'
    sample_data = [
      {
        "asks": [
          ["40001.1", "10", "0", "4"], # 400,011 USD
          ["40001.0", "0.5", "0", "2"],
          ["40000.5", "1.2", "0", "1"],
          ["40000.1", "5", "0", "5"],   # 200,000 USD
          ["40000.0", "2.1", "0", "3"]
        ],
        "bids": [
          ["39999.9", "15", "0", "3"],  # 599,998 USD (Parede)
          ["39999.8", "2.5", "0", "1"],
          ["39999.5", "3.1", "0", "2"],
          ["39999.0", "8", "0", "6"],   # 319,992 USD
          ["39998.5", "1.8", "0", "1"]
        ],
        "ts": "1639946888123",
        "checksum": -123456789
      }
    ]

    engine.update_book(sample_data)

    print("Livro de Ordens Atualizado:")
    print(f"Bids: {engine.bids}")
    print(f"Asks: {engine.asks}")
    print("-" * 30)

    # Testar a deteção de paredes de liquidez
    threshold = 500000  # Limiar de $500,000 USD
    walls = engine.find_liquidity_walls(threshold)

    print(f"A procurar por paredes de liquidez com um limiar de ${threshold:,} USD...")
    print(f"Paredes de Compra Encontradas: {walls['bid_walls']}")
    print(f"Paredes de Venda Encontradas: {walls['ask_walls']}")

    # Exemplo de nenhuma parede encontrada
    threshold_high = 1000000
    walls_high = engine.find_liquidity_walls(threshold_high)
    print(f"\nA procurar por paredes com um limiar de ${threshold_high:,} USD...")
    print(f"Paredes de Compra Encontradas: {walls_high['bid_walls']}")
    print(f"Paredes de Venda Encontradas: {walls_high['ask_walls']}")