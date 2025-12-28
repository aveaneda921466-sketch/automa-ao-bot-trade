# core/state_manager.py

import redis
import os
import json
import logging
from datetime import datetime

class StateManager:
    """
    gere a conexão e as operações com o Redis para persistir o estado do bot.
    """
    def __init__(self):
        redis_host = os.getenv('REDIS_HOST', 'localhost')
        try:
            self.r = redis.Redis(host=redis_host, port=6379, db=0, decode_responses=True)
            self.r.ping()
            logging.info(f"Conectado ao Redis em {redis_host}.")
        except redis.exceptions.ConnectionError:
            logging.warning(f"AVISO: Não foi possível conectar ao Redis em {redis_host}. O bot irá funcionar sem persistência de estado.")
            self.r = None

    def is_connected(self):
        """Verifica se a conexão com o Redis está ativa."""
        return self.r is not None

    def save_position(self, symbol, position_data):
        """Guarda os dados de uma posição aberta no Redis."""
        if not self.is_connected(): return

        # O Redis guarda strings, por isso serializamos o objeto para JSON
        key = f"position:{symbol}"
        self.r.set(key, json.dumps(position_data))
        logging.debug(f"Posição para {symbol} guardada no Redis.")

    def get_position(self, symbol):
        """Obtém os dados de uma posição do Redis."""
        if not self.is_connected(): return None

        key = f"position:{symbol}"
        data = self.r.get(key)
        return json.loads(data) if data else None

    def get_all_positions(self):
        """Retorna todas as posições abertas guardadas no Redis."""
        if not self.is_connected(): return []

        positions = []
        # Procura por todas as chaves que correspondem ao padrão 'position:*'
        for key in self.r.scan_iter("position:*"):
            data = self.r.get(key)
            if data:
                positions.append(json.loads(data))
        return positions

    def delete_position(self, symbol):
        """Remove os dados de uma posição do Redis."""
        if not self.is_connected(): return

        key = f"position:{symbol}"
        self.r.delete(key)
        logging.debug(f"Posição para {symbol} removida do Redis.")

    def get_daily_pnl(self):
        """Obtém o P&L (Profit and Loss) acumulado para o dia atual."""
        if not self.is_connected(): return 0.0

        # A chave inclui a data para que o P&L seja reiniciado todos os dias
        key = f"pnl:{datetime.utcnow().strftime('%Y-%m-%d')}"
        pnl = self.r.get(key)
        return float(pnl) if pnl else 0.0

    def update_daily_pnl(self, pnl_change):
        """Atualiza o P&L diário com o resultado de uma trade."""
        if not self.is_connected(): return

        key = f"pnl:{datetime.utcnow().strftime('%Y-%m-%d')}"
        # `incrbyfloat` é atómico, o que é seguro para operações concorrentes
        self.r.incrbyfloat(key, pnl_change)
        # Define um tempo de expiração de 24 horas para a chave
        self.r.expire(key, 86400)