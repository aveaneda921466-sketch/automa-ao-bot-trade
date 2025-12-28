# tests/test_cvd_real.py

import unittest
import pandas as pd
import asyncio
import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from src.orderflow.cvd_real import CVDRealTimeEngine
from src.utils.config import load_config

class TestCVDRealTimeEngine(unittest.TestCase):

    def test_calculo_cvd_simples(self):
        """Testa o cálculo básico do CVD a partir de uma série de trades."""
        config = load_config('config.ini')
        trade_queue = asyncio.Queue()
        symbol = 'BTC/USDT'

        # Dados de trade de exemplo
        trades = [
            {'ts': '1672531200000', 'sz': '0.1', 'side': 'buy'},    # CVD = 0.1
            {'ts': '1672531201000', 'sz': '0.2', 'side': 'sell'},   # CVD = -0.1
            {'ts': '1672531201000', 'sz': '0.05', 'side': 'sell'},  # CVD = -0.15 (agregado)
            {'ts': '1672531202000', 'sz': '0.3', 'side': 'buy'},    # CVD = 0.15
        ]

        async def run_test():
            # Cria a instância do motor com os argumentos corretos
            cvd_engine = CVDRealTimeEngine(symbol, trade_queue, config)
            await cvd_engine.start()

            # Coloca os trades na fila
            for trade in trades:
                await trade_queue.put(trade)

            # Dá um pequeno tempo para o processamento assíncrono
            await asyncio.sleep(0.1)
            cvd_engine.stop()

            return cvd_engine.cvd_df

        # Executa o teste
        cvd_df = asyncio.run(run_test())

        # --- Verificações ---
        self.assertFalse(cvd_df.empty, "O DataFrame de CVD não deveria estar vazio.")

        # Converte o índice para um tipo consistente, se necessário
        if not isinstance(cvd_df.index, pd.DatetimeIndex):
            cvd_df.index = pd.to_datetime(cvd_df.index)

        # Verifica os valores de CVD esperados em cada segundo
        self.assertAlmostEqual(cvd_df.loc[pd.to_datetime('2023-01-01 00:00:00')]['cvd'], 0.1)
        self.assertAlmostEqual(cvd_df.loc[pd.to_datetime('2023-01-01 00:00:01')]['cvd'], -0.15)
        self.assertAlmostEqual(cvd_df.loc[pd.to_datetime('2023-01-01 00:00:02')]['cvd'], 0.15)

        # Verifica se os trades no mesmo segundo foram agregados corretamente
        self.assertEqual(len(cvd_df), 3, "Deveria haver 3 linhas no DF, uma para cada segundo.")

if __name__ == '__main__':
    unittest.main()