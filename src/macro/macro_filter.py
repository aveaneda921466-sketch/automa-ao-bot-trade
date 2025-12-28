# macro/macro_filter.py

import pandas as pd
import logging
import requests
from datetime import datetime, timedelta, date

class MacroFilter:
    def __init__(self, config):
        self.config = config
        self.block_minutes_before = timedelta(minutes=config.getint('MACRO', 'BLOCK_MINUTES_BEFORE_EVENT', fallback=15))
        self.block_minutes_after = timedelta(minutes=config.getint('MACRO', 'BLOCK_MINUTES_AFTER_EVENT', fallback=15))
        self.economic_calendar = self._fetch_finnhub_calendar()

    def _fetch_finnhub_calendar(self):
        """
        Busca o calendário económico da API da Finnhub.
        """
        api_key = self.config.get('FINNHUB', 'API_KEY', fallback=None)
        if not api_key:
            logging.warning("API Key da Finnhub não definida. O filtro macro não será ativado.")
            return pd.DataFrame()

        try:
            today = date.today()
            url = f"https://finnhub.io/api/v1/calendar/economic?from={today}&to={today + timedelta(days=7)}&token={api_key}"
            response = requests.get(url)
            response.raise_for_status()
            data = response.json().get('economicCalendar', [])

            if not data: return pd.DataFrame()

            df = pd.DataFrame(data)
            # Filtra por eventos de alto impacto nos EUA
            df = df[(df['impact'] == 'high') & (df['country'] == 'US')].copy()
            df['timestamp_utc'] = pd.to_datetime(df['time'], unit='s')

            logging.info(f"{len(df)} eventos macro de alto impacto carregados da Finnhub.")
            return df

        except Exception as e:
            logging.error(f"Falha ao obter calendário económico da Finnhub: {e}")
            return pd.DataFrame()

    def is_safe_to_trade(self):
        if self.economic_calendar.empty:
            return True # Se não há calendário, não bloqueia

        now_utc = datetime.utcnow()
        for _, event in self.economic_calendar.iterrows():
            event_time = event['timestamp_utc']
            if (event_time - self.block_minutes_before) <= now_utc <= (event_time + self.block_minutes_after):
                logging.warning(f"TRADE BLOQUEADO: Próximo ao evento de alto impacto '{event['event']}'")
                return False
        return True

if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO)
    from utils.config import load_config
    config = load_config()
    macro_filter = MacroFilter(config)

    print(f"É seguro operar agora? -> {macro_filter.is_safe_to_trade()}")
    print("\\n--- Próximos Eventos de Alto Impacto (EUA) ---")
    print(macro_filter.economic_calendar)