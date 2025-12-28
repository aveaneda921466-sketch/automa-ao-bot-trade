#!/bin/bash

# run.sh
# Script para iniciar o bot de trading, garantindo que os ficheiros de volume existem.

# Aborta o script se qualquer comando falhar
set -e

echo "--- A iniciar o Bot de Trading ---"

# 1. Garante que o ficheiro de configuração existe.
if [ ! -f "config.ini" ]; then
    echo "AVISO: O ficheiro 'config.ini' não foi encontrado. A copiar de 'config.ini.template'..."
    cp config.ini.template config.ini
    echo "!!! IMPORTANTE: Edite o ficheiro 'config.ini' com as suas chaves de API antes de continuar. !!!"
    exit 1
fi

# 2. Cria os ficheiros de volume para prevenir o bug de montagem de diretórios do Docker.
echo "--> A garantir que os ficheiros de volume existem..."
touch paper_trades.csv trading_bot.log

# 3. Inicia os containers em modo 'detached' (segundo plano).
echo "--> A construir e a iniciar os containers do Docker..."
docker-compose up -d --build

echo ""
echo "--- Bot de Trading iniciado com sucesso! ---"
echo ""
echo "Para ver os logs em tempo real, use o comando:"
echo "  docker-compose logs -f"
echo ""
echo "Para parar o bot, use o comando:"
echo "  docker-compose down"
echo ""