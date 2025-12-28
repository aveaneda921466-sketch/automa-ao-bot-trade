# Usar uma imagem oficial do Python como base
FROM python:3.11-slim

# Definir o diretório de trabalho dentro do container
WORKDIR /app

# Copiar o ficheiro de requisitos primeiro para aproveitar o cache do Docker
COPY requirements.txt .

# Instalar as dependências
RUN pip install --no-cache-dir -r requirements.txt

# Copiar todo o código do projeto para o diretório de trabalho
COPY . .

# Copia e torna o script de entrada executável
COPY entrypoint.sh .
RUN chmod +x entrypoint.sh

# Define o script de entrada como o comando a ser executado
ENTRYPOINT ["./entrypoint.sh"]