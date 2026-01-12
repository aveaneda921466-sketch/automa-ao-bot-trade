#!/bin/bash

# deploy.sh
# Script para configurar um novo servidor Linux (Ubuntu/Debian) para executar o bot de trading.

# Aborta o script se qualquer comando falhar
set -e

echo "--- Início da Configuração do Servidor para o Bot de Trading ---"

# --- 1. ATUALIZAR O SISTEMA ---
echo "--> Atualizando os pacotes do sistema..."
sudo apt-get update
sudo apt-get upgrade -y

# --- 2. INSTALAR DEPENDÊNCIAS PARA DOCKER ---
echo "--> Instalando dependências necessárias..."
sudo apt-get install -y \
    ca-certificates \
    curl \
    gnupg

# --- 3. ADICIONAR O REPOSITÓRIO OFICIAL DO DOCKER ---
echo "--> Configurando o repositório oficial do Docker..."
sudo install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg | sudo gpg --dearmor -o /etc/apt/keyrings/docker.gpg
sudo chmod a+r /etc/apt/keyrings/docker.gpg

echo \
  "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu \
  $(. /etc/os-release && echo "$VERSION_CODENAME") stable" | \
  sudo tee /etc/apt/sources.list.d/docker.list > /dev/null
sudo apt-get update

# --- 4. INSTALAR DOCKER E DOCKER COMPOSE ---
echo "--> Instalando Docker Engine e Docker Compose..."
sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin

# --- 5. CONFIGURAR PERMISSÕES DO DOCKER ---
echo "--> Adicionando o utilizador atual ao grupo 'docker'..."
sudo usermod -aG docker $USER
echo "!!! IMPORTANTE: Para que as permissões do Docker tenham efeito, precisa de fazer logout e login novamente no servidor. !!!"

# --- 6. INSTRUÇÕES FINAIS ---
echo ""
echo "--- CONFIGURAÇÃO DO AMBIENTE CONCLUÍDA! ---"
echo ""
echo "Próximos Passos:"
echo "1.  Faça logout e login novamente neste terminal para aplicar as permissões do Docker."
echo "    ssh user@your_server_ip"
echo ""
echo "2.  Clone o repositório do seu bot para o servidor:"
echo "    git clone <URL_DO_SEU_REPOSITORIO>"
echo ""
echo "3.  Entre na pasta do projeto:"
echo "    cd <NOME_DA_PASTA_DO_PROJETO>"
echo ""
echo "4.  Crie o seu ficheiro de configuração a partir do template:"
echo "    cp config.ini.template config.ini"
echo ""
echo "5.  Edite o ficheiro 'config.ini' com as suas chaves de API e outras configurações:"
echo "    nano config.ini"
echo ""
echo "6.  Torne o script de execução 'run.sh' executável:"
echo "    chmod +x run.sh"
echo ""
echo "7.  Inicie o bot com o script de execução:"
echo "    ./run.sh"
echo ""
echo "7.  Para ver os logs do bot em tempo real, use o comando:"
echo "    docker-compose logs -f"
echo ""
echo "O seu bot está agora pronto para ser executado!"
echo ""