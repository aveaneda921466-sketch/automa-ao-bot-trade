# tests/test_risk_manager.py
import unittest
import pandas as pd
import asyncio
from unittest.mock import MagicMock, PropertyMock

# Adaptação para o caminho do projeto, assumindo que os testes são executados da raiz
import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from src.core.risk_manager import RiskManager

class TestRiskManagerCorrelationFilter(unittest.TestCase):

    def setUp(self):
        """Configura um ambiente de teste limpo para cada teste."""
        self.config = MagicMock()
        self.state_manager = MagicMock()
        self.symbol_managers = {}

        # Configurações padrão para os testes
        self.mock_config_values = {
            'RISK.ENABLE_CORRELATION_FILTER': True,
            'RISK.CORRELATION_THRESHOLD': 0.8,
            'RISK.CORRELATION_PERIOD': 100,
            'RISK.MAX_CONCURRENT_TRADES': 5,
            'RISK.MAX_DAILY_LOSS_PCT': 2.0,
            'TRADING.CAPITAL_INICIAL': 1000.0,
            'TRADING.RISCO_POR_TRADE_PCT': 1.0,
        }

        def mock_side_effect(section, key, fallback=None):
            lookup_key = f"{section}.{key}"
            return self.mock_config_values.get(lookup_key, fallback)

        self.config.getboolean.side_effect = mock_side_effect
        self.config.getfloat.side_effect = mock_side_effect
        self.config.getint.side_effect = mock_side_effect

        self.state_manager.get_daily_pnl.return_value = 0.0 # Sem perdas diárias por padrão

        self.risk_manager = RiskManager(self.config, self.state_manager, self.symbol_managers)

    def _create_mock_symbol_manager(self, symbol, close_prices):
        """Cria um mock de SymbolManager com dados históricos específicos."""
        mock_sm = MagicMock()
        df = pd.DataFrame({'close': close_prices})
        # Garante que o dataframe tenha um índice de tempo, mesmo que simples
        df.index = pd.to_datetime(pd.RangeIndex(start=0, stop=len(df), step=1), unit='D')
        mock_sm.get_historical_data.return_value = df
        self.symbol_managers[symbol] = mock_sm

    def test_filtro_correlacao_desativado(self):
        """Verifica se o trade é permitido quando o filtro está desativado, mesmo com alta correlação."""
        self.mock_config_values['RISK.ENABLE_CORRELATION_FILTER'] = False
        # Recria o risk_manager com a nova configuração, que irá ler os valores atualizados do mock
        self.risk_manager = RiskManager(self.config, self.state_manager, self.symbol_managers)

        # Dados altamente correlacionados
        self._create_mock_symbol_manager('BTCUSDT', range(100, 200))
        self._create_mock_symbol_manager('ETHUSDT', [x * 1.5 for x in range(100, 200)])
        self.risk_manager.active_positions_risk = {'BTCUSDT': 100}

        result = asyncio.run(self.risk_manager.pode_abrir_nova_posicao('ETHUSDT'))
        self.assertTrue(result)

    def test_sem_posicoes_ativas(self):
        """Verifica se o trade é permitido se não houver posições ativas."""
        self._create_mock_symbol_manager('BTCUSDT', range(100, 200))

        result = asyncio.run(self.risk_manager.pode_abrir_nova_posicao('BTCUSDT'))
        self.assertTrue(result)

    def test_trade_altamente_correlacionado_bloqueado(self):
        """Verifica se um trade é bloqueado se a correlação for maior que o limiar."""
        # Dados com correlação de 1.0
        self._create_mock_symbol_manager('BTCUSDT', range(100, 200))
        self._create_mock_symbol_manager('ETHUSDT', range(100, 200))
        self.risk_manager.active_positions_risk = {'BTCUSDT': 100}

        result = asyncio.run(self.risk_manager.pode_abrir_nova_posicao('ETHUSDT'))
        self.assertFalse(result)

    def test_trade_baixa_correlacao_permitido(self):
        """Verifica se um trade é permitido se a correlação for menor que o limiar."""
        # Dados com baixa correlação
        self._create_mock_symbol_manager('BTCUSDT', range(100, 200))
        self._create_mock_symbol_manager('LINKUSDT', list(range(150, 200)) + list(range(100, 150))) # Dados misturados
        self.risk_manager.active_positions_risk = {'BTCUSDT': 100}

        result = asyncio.run(self.risk_manager.pode_abrir_nova_posicao('LINKUSDT'))
        self.assertTrue(result)

    def test_trade_correlacao_negativa_alta_bloqueado(self):
        """Verifica se um trade é bloqueado se o valor absoluto da correlação negativa for maior que o limiar."""
        # Dados com correlação de -1.0
        self._create_mock_symbol_manager('BTCUSDT', range(100, 200))
        self._create_mock_symbol_manager('SOLUSDT', sorted(range(100, 200), reverse=True))
        self.risk_manager.active_positions_risk = {'BTCUSDT': 100}

        result = asyncio.run(self.risk_manager.pode_abrir_nova_posicao('SOLUSDT'))
        self.assertFalse(result)

    def test_dados_insuficientes_para_correlacao(self):
        """Verifica se o trade é permitido se não houver dados históricos suficientes."""
        self._create_mock_symbol_manager('BTCUSDT', range(100, 200))
        self._create_mock_symbol_manager('ADAUSDT', range(10)) # Apenas 10 pontos de dados
        self.risk_manager.active_positions_risk = {'BTCUSDT': 100}

        result = asyncio.run(self.risk_manager.pode_abrir_nova_posicao('ADAUSDT'))
        self.assertTrue(result)

if __name__ == '__main__':
    unittest.main()
