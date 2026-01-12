# Bot de Trading Profissional para Criptomoedas

Este repositório contém o código-fonte de um bot de trading algorítmico completo, projetado para operar nos mercados de criptomoedas (BTC/USDT e ETH/USDT) na exchange OKX. O sistema é modular, profissional e inclui ferramentas para backtesting, otimização e execução de trades em tempo real (tanto em modo simulado como real).

## Arquitetura

O projeto segue uma arquitetura modular para garantir a separação de responsabilidades e a manutenibilidade:

- **/src**: Contém todo o código-fonte principal.
  - **/data**: Módulos para aquisição de dados, tanto históricos (`downloader.py`) como em tempo real (`data_feed.py`).
  - **/strategy**: A lógica de trading (`main_strategy.py`), que inclui a análise de indicadores (EMAs) e Smart Money Concepts (SMC).
  - **/backtesting**: O motor de simulação (`engine.py`) que testa a estratégia em dados históricos.
  - **/risk**: O módulo de gestão de risco (`manager.py`), que calcula o tamanho da posição, gere o drawdown, etc.
  - **/live**: Módulos para a execução ao vivo, incluindo o executor de ordens simulado e real (`execution.py`).
  - **/utils**: Funções de utilidade para logging e configuração.
- **run_backtest.py**: Script principal para executar o motor de backtesting.
- **optimizer.py**: Script principal para otimizar os parâmetros da estratégia.
- **run_live.py**: Script principal para executar o bot em tempo real (paper ou live trading).
- **Dockerfile**: Define o ambiente para "containerizar" a aplicação.
- **docker-compose.yml**: Orquestra a execução do container Docker.

---

## Guia de Início Rápido

### 1. Pré-requisitos

- Python 3.10+
- Docker e Docker Compose (recomendado)

### 2. Instalação e Configuração

**a) Clone o repositório:**
```bash
git clone <url_do_repositorio>
cd <nome_do_repositorio>
```

**b) Crie o seu ficheiro de configuração:**
Copie o template de configuração e preencha-o com as suas informações.
```bash
cp config.ini.template config.ini
```
Abra `config.ini` e preencha:
- `MODE`: `paper` para simulação, `live` para trading real.
- `WEBHOOK_URL`: O seu URL do N8N para receber os sinais.
- `OKX_API_KEY`, `OKX_API_SECRET`, `OKX_API_PASSWORD`: As suas credenciais da API da OKX.
- `TP_TARGETS_RR` e `TP_CLOSE_PCT`: Para configurar a nova funcionalidade de lucros parciais. Deixe em branco para usar um único TP gerido pelo Trailing Stop.

**Parâmetros da Estratégia (Novo):**
A secção `[STRATEGY]` no ficheiro de configuração controla a nova lógica de pontuação. Pode ajustar os pesos de cada componente para refinar o comportamento do bot:
- `SMC_BIAS_WEIGHT`: Peso para o viés de alta/baixa do Smart Money Concepts.
- `CVD_DIVERGENCE_WEIGHT`: Peso para a divergência do Cumulative Volume Delta.
- `ETF_FLOW_WEIGHT`: Peso para o fluxo de capital nos ETFs.
- `LIQUIDITY_WALL_WEIGHT`: Peso para as "paredes de liquidez" no order book.
- `SCORE_THRESHOLD`: O limiar de pontuação que um sinal deve atingir para ser considerado válido para um trade (ex: 80).

**c) Instale as dependências:**
```bash
pip install -r requirements.txt
```

---

## Manual de Operação

### Como Descarregar Dados Históricos

Para alimentar o backtester e o otimizador, primeiro descarregue os dados de mercado.

```bash
# O script está configurado por padrão para descarregar 12 meses de dados de 1 minuto
python3 src/data/downloader.py
```
Isto irá criar um ficheiro `BTC_USDT_1m_historical_data.csv`.

### Como Executar o Backtester

Para testar a performance da estratégia com os parâmetros padrão nos dados descarregados:

```bash
python3 run_backtest.py
```
O relatório de performance será exibido no final e guardado no `trading_bot.log`.

### Como Otimizar a Estratégia

Para encontrar a melhor combinação de parâmetros para a sua estratégia:

1.  Abra o `optimizer.py` e ajuste o `param_space` com os valores que deseja testar.
2.  Execute o otimizador:
    ```bash
    python3 optimizer.py
    ```
Este processo é computacionalmente intensivo. No final, ele irá imprimir os melhores resultados e guardar um relatório completo em `optimization_results.csv`.

### Como Executar o Bot (Paper Trading)

Para executar o bot em modo de simulação com dados de mercado em tempo real:

1.  Certifique-se de que `MODE = paper` no seu `config.ini`.
2.  Execute o script principal:
    ```bash
    python3 run_live.py
    ```
O bot irá começar a receber dados e a registar os trades que teria executado no ficheiro `paper_trades.csv`.

### Como Ativar o Trading Real (Live)

**AVISO: Use por sua conta e risco. Certifique-se de que testou exaustivamente a sua estratégia.**

1.  Certifique-se de que as suas chaves de API da OKX estão corretamente preenchidas no `config.ini`.
2.  Mude o modo para `live`:
    ```ini
    [TRADING]
    MODE = live
    ```
3.  Execute o script principal:
    ```bash
    python3 run_live.py
    ```
O bot irá agora enviar ordens reais para a sua conta na OKX.

---

## Execução com Docker (Recomendado)

Para uma implementação mais robusta, use o Docker.

**1. Construa a imagem:**
```bash
docker-compose build
```

**2. Execute o bot em modo paper trading:**
```bash
docker-compose up
```

Para executar outros comandos (como o downloader) dentro do container:
```bash
docker-compose run --rm trading_bot python3 src/data/downloader.py
```

---

## Implementação em Servidor (VPS)

Para implementar o bot num servidor dedicado (ex: uma VPS na DigitalOcean, AWS, etc.) para que ele possa correr 24/7, siga estes passos:

**1. Configure o Servidor Automaticamente:**
   - Copie o script `deploy.sh` para o seu novo servidor.
   - Execute o script para instalar o Docker e configurar todo o ambiente:
     ```bash
     chmod +x deploy.sh
     ./deploy.sh
     ```
   - **Importante:** No final da execução, faça logout e login novamente no servidor para que as permissões do Docker sejam aplicadas.

**2. Siga as Instruções Finais:**
   - Após o login, o script `deploy.sh` terá impresso as instruções finais. Siga-as para clonar o seu repositório, criar o `config.ini` e iniciar o bot com `docker-compose up -d`.

O seu bot estará então a correr de forma autónoma no servidor.