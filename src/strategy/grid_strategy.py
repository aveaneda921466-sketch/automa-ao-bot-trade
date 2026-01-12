# src/strategy/grid_strategy.py

import logging
import pandas as pd
import numpy as np

class GridStrategy:
    """
    Implementa uma estratégia de Grid Trading para operar em mercados laterais.
    A estratégia define um canal e cria uma grelha de ordens de compra e venda
    para lucrar com as oscilações dentro desse canal.
    """
    def __init__(self, config, capital_inicial):
        """
        Inicializa a estratégia de Grid.

        Args:
            config (ConfigParser): Objeto de configuração.
            capital_inicial (float): O capital inicial disponível para a estratégia.
        """
        self.config = config
        self.capital = capital_inicial

        # Carrega os parâmetros da configuração
        self.grid_levels = config.getint('GRID_STRATEGY', 'GRID_LEVELS', fallback=5)
        self.range_lookback = config.getint('GRID_STRATEGY', 'GRID_RANGE_LOOKBACK', fallback=24)
        self.stop_loss_factor = config.getfloat('GRID_STRATEGY', 'GRID_STOP_LOSS_FACTOR', fallback=1.5)

        self.grid_lines = []
        self.active_grid = False
        self.channel_high = None
        self.channel_low = None
        self.channel_stop_loss = None

    def process_candle(self, candle, historical_data):
        """
        Ponto de entrada principal para a estratégia a cada nova vela.
        Decide se deve iniciar uma nova grelha ou gerir uma existente.
        """
        if not self.active_grid:
            self.iniciar_nova_grelha(candle, historical_data)
        else:
            self.gerir_grelha_ativa(candle)

        # Esta estratégia não gera um sinal único, mas sim gere um conjunto de ordens.
        # O retorno pode ser usado para logging ou outras ações no futuro.
        return {'status': 'grid_active' if self.active_grid else 'grid_inactive'}

    def iniciar_nova_grelha(self, candle, historical_data):
        """
        Define o canal de negociação e cria a grelha de ordens.
        """
        logging.info(f"GRID: A iniciar nova grelha em {candle.name}.")

        # 1. Definir o Canal
        lookback_data = historical_data.iloc[-self.range_lookback:]
        self.channel_high = lookback_data['high'].max()
        self.channel_low = lookback_data['low'].min()

        if self.channel_high == self.channel_low:
            logging.warning("GRID: Range do canal é zero. A aguardar pela próxima vela.")
            return

        # 2. Criar a Grelha
        step_size = (self.channel_high - self.channel_low) / self.grid_levels
        self.grid_lines = []

        for i in range(1, self.grid_levels + 1):
            buy_price = self.channel_low + (i - 1) * step_size
            sell_price = self.channel_high - (i - 1) * step_size

            # Adiciona ordens de compra e venda à grelha
            self.grid_lines.append({'price': buy_price, 'type': 'BUY', 'status': 'OPEN'})
            self.grid_lines.append({'price': sell_price, 'type': 'SELL', 'status': 'OPEN'})

        # 3. Definir o Stop-Loss do Canal
        channel_range = self.channel_high - self.channel_low
        self.channel_stop_loss = {
            'upper': self.channel_high + (channel_range * self.stop_loss_factor),
            'lower': self.channel_low - (channel_range * self.stop_loss_factor)
        }

        self.active_grid = True
        logging.info(f"GRID: Grelha ativada. Canal: [{self.channel_low:.2f} - {self.channel_high:.2f}]. SLs: [{self.channel_stop_loss['lower']:.2f}, {self.channel_stop_loss['upper']:.2f}]")

    def gerir_grelha_ativa(self, candle):
        """
        Verifica se alguma ordem da grelha foi atingida ou se o stop do canal foi acionado.
        (NOTA: Esta é uma simulação simplificada. Numa implementação real, a gestão de
        ordens seria mais complexa e gerida pelo executor.)
        """
        # 1. Verificar o Stop-Loss do Canal
        if candle['high'] > self.channel_stop_loss['upper'] or candle['low'] < self.channel_stop_loss['lower']:
            logging.warning(f"GRID: Stop-loss do canal atingido em {candle.name}. A desativar grelha.")
            self.resetar_grelha()
            return

        # 2. Simular a execução de ordens (lógica a ser expandida no backtester)
        # O backtester irá iterar sobre self.grid_lines para simular as execuções.
        pass

    def resetar_grelha(self):
        """
        Limpa a grelha ativa e redefine o estado.
        """
        self.grid_lines = []
        self.active_grid = False
        self.channel_high = None
        self.channel_low = None
        self.channel_stop_loss = None
        logging.info("GRID: Grelha foi resetada.")
