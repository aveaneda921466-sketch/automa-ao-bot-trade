# orderflow/cvd_real.py

import asyncio
import pandas as pd
import logging
from scipy.signal import find_peaks

class CVDRealTimeEngine:
    """
    Calcula o Cumulative Volume Delta (CVD) em tempo real a partir de um
    feed de trades e detecta divergências.
    """
    def __init__(self, symbol, trade_queue, config):
        self.symbol = symbol
        self.trade_queue = trade_queue
        self.config = config
        self.lookback = config.getint('ORDERFLOW', 'CVD_LOOKBACK', fallback=15)

        self.ohlcv_data = pd.DataFrame() # É atualizado pelo SymbolManager
        self.cvd_df = pd.DataFrame(columns=['timestamp', 'delta', 'cvd']).set_index('timestamp')
        self.last_timestamp = pd.Timestamp(0)

        self._running = False
        self.task = None

    async def _process_trades_loop(self):
        """Consome trades da fila e atualiza o DataFrame de CVD."""
        logging.info(f"A iniciar o consumidor de trades de CVD para {self.symbol}")
        while self._running:
            try:
                trade = await asyncio.wait_for(self.trade_queue.get(), timeout=1.0)

                timestamp = pd.to_datetime(trade['ts'], unit='ms').floor('S')
                volume = float(trade['sz'])
                side = trade['side']
                delta = volume if side == 'buy' else -volume

                last_cvd = self.cvd_df['cvd'].iloc[-1] if not self.cvd_df.empty else 0

                if timestamp > self.last_timestamp:
                    new_row = pd.DataFrame([{'delta': delta, 'cvd': last_cvd + delta}], index=[timestamp])
                    self.cvd_df = pd.concat([self.cvd_df, new_row])
                else:
                    self.cvd_df.loc[timestamp, 'delta'] += delta
                    self.cvd_df.loc[timestamp, 'cvd'] += delta

                self.last_timestamp = timestamp
                if len(self.cvd_df) > 5000: self.cvd_df = self.cvd_df.iloc[-5000:]

                self.trade_queue.task_done()
            except asyncio.TimeoutError:
                continue # Continua à espera se não houver trades
            except asyncio.CancelledError:
                logging.info(f"Consumidor de trades de CVD para {self.symbol} cancelado.")
                break
            except Exception as e:
                logging.error(f"Erro no consumidor de CVD para {self.symbol}: {e}")
                await asyncio.sleep(1)

    def detetar_divergencia(self):
        """Detecta divergências entre os swing points do preço e do CVD."""
        if len(self.cvd_df) < self.lookback * 2 or len(self.ohlcv_data) < self.lookback * 2:
            return 'none'

        aligned_ohlcv = self.ohlcv_data[~self.ohlcv_data.index.duplicated()].reindex(self.cvd_df.index, method='ffill').dropna()
        if len(aligned_ohlcv) < self.lookback * 2: return 'none'

        price_highs_idx, _ = find_peaks(aligned_ohlcv['high'], distance=self.lookback)
        price_lows_idx, _ = find_peaks(-aligned_ohlcv['low'], distance=self.lookback)
        cvd_highs_idx, _ = find_peaks(self.cvd_df['cvd'], distance=self.lookback)
        cvd_lows_idx, _ = find_peaks(-self.cvd_df['cvd'], distance=self.lookback)

        if len(price_lows_idx) >= 2 and len(cvd_lows_idx) >= 2:
            if aligned_ohlcv['low'].iloc[price_lows_idx[-1]] < aligned_ohlcv['low'].iloc[price_lows_idx[-2]]:
                if self.cvd_df['cvd'].iloc[cvd_lows_idx[-1]] > self.cvd_df['cvd'].iloc[cvd_lows_idx[-2]]:
                    return 'bullish'

        if len(price_highs_idx) >= 2 and len(cvd_highs_idx) >= 2:
            if aligned_ohlcv['high'].iloc[price_highs_idx[-1]] > aligned_ohlcv['high'].iloc[price_highs_idx[-2]]:
                if self.cvd_df['cvd'].iloc[cvd_highs_idx[-1]] < self.cvd_df['cvd'].iloc[cvd_highs_idx[-2]]:
                    return 'bearish'

        return 'none'

    def get_analysis_summary(self):
        return {
            "divergence": self.detetar_divergencia(),
            "last_cvd_value": self.cvd_df['cvd'].iloc[-1] if not self.cvd_df.empty else 0
        }

    async def start(self):
        if not self._running:
            self._running = True
            self.task = asyncio.create_task(self._process_trades_loop())
            logging.info(f"Motor de CVD em tempo real para {self.symbol} iniciado.")

    def stop(self):
        self._running = False
        if self.task:
            self.task.cancel()
            # O ideal seria esperar pela tarefa aqui, mas para manter a simplicidade:
            self.task = None
        logging.info(f"Motor de CVD em tempo real para {self.symbol} parado.")