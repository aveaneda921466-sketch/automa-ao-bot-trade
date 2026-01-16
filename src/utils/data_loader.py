# src/utils/data_loader.py

import pandas as pd
import logging
from src.regime.market_regime import MarketRegimeDetector

class DataLoader:
    def __init__(self, filepath, timeframe, config):
        self.filepath = filepath
        self.timeframe = timeframe
        self.config = config
        self.aligned_data = self._load_and_prepare_data()

    def _load_and_prepare_data(self):
        """Função unificada que levanta uma exceção em caso de falha."""
        try:
            logging.info(f"A iniciar o pipeline de dados de: {self.filepath}")

            # 1. Carregar Dados Principais
            main_data = pd.read_csv(self.filepath)
            main_data['timestamp'] = pd.to_datetime(main_data['timestamp'])
            main_data.set_index('timestamp', inplace=True)

            # 2. Gerar Dados Macro
            macro_data = main_data.resample('D').agg({
                'open': 'first', 'high': 'max', 'low': 'min', 'close': 'last', 'volume': 'sum'
            }).dropna()

            # 3. Alinhar Dados
            aligned_data = pd.merge_asof(
                main_data.sort_index(),
                macro_data.rename(columns=lambda x: f"macro_{x}"),
                left_index=True, right_index=True, direction='forward'
            ).dropna()

            # 4. Adicionar Features de Regime
            strategy_config = dict(self.config.items('STRATEGY'))
            regime_detector = MarketRegimeDetector(strategy_config)
            regime_detector.fit(macro_data)

            regime_results = [regime_detector.get_regime(ts) for ts in aligned_data.index]
            aligned_data['regime'] = [res[0].value if res and res[0] else 'N/A' for res in regime_results]
            aligned_data['regime_numeric'] = aligned_data['regime'].map({'BULL': 1, 'BEAR': -1, 'SIDEWAYS': 0}).fillna(0)

            logging.info("Pipeline de dados concluído com sucesso.")
            return aligned_data

        except FileNotFoundError:
            raise FileNotFoundError(f"Ficheiro de dados não encontrado: {self.filepath}")
        except Exception as e:
            raise IOError(f"Falha no pipeline de preparação de dados: {e}")

    def get_data(self):
        return self.aligned_data
