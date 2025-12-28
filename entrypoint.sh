#!/bin/sh
# entrypoint.sh

# Inicia o servidor da API em segundo plano
echo "A iniciar o servidor da API de Sentimento..."
gunicorn --bind 0.0.0.0:5001 --workers 1 src.api.server:app &

# Inicia o processo principal do bot em primeiro plano
echo "A iniciar o bot de trading..."
exec python3 run_live.py