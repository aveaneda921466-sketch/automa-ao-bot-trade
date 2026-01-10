# src/drl/evaluate_agent.py

import argparse
import logging
import os
import pandas as pd
from stable_baselines3 import SAC

from src.utils.config import load_config
from src.drl.environment import TradingEnv
from src.utils.data_loader import DataLoader

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

def calculate_performance_metrics(trades, initial_balance):
    """Calcula e imprime as métricas de performance a partir de uma lista de trades."""
    if not trades:
        logging.warning("Não foram executados trades para calcular as métricas.")
        return

    trade_df = pd.DataFrame(trades)
    trade_df['return'] = trade_df['price'].pct_change()

    # Calcular Retorno Total
    final_balance = trades[-1].get('net_worth', initial_balance)
    total_return_pct = ((final_balance - initial_balance) / initial_balance) * 100

    # Calcular Sharpe Ratio
    sharpe_ratio = 0
    if not trade_df['return'].empty and trade_df['return'].std() > 0:
        sharpe_ratio = (trade_df['return'].mean() / trade_df['return'].std()) * np.sqrt(252) # Anualizado

    # Calcular Drawdown Máximo
    trade_df['cumulative_return'] = (1 + trade_df['return']).cumprod()
    trade_df['peak'] = trade_df['cumulative_return'].cummax()
    trade_df['drawdown'] = (trade_df['cumulative_return'] - trade_df['peak']) / trade_df['peak']
    max_drawdown_pct = trade_df['drawdown'].min() * 100

    logging.info("--- Métricas de Performance da Avaliação ---")
    logging.info(f"Retorno Total: {total_return_pct:.2f}%")
    logging.info(f"Sharpe Ratio (Anualizado): {sharpe_ratio:.2f}")
    logging.info(f"Drawdown Máximo: {max_drawdown_pct:.2f}%")
    logging.info(f"Total de Trades: {len(trades)}")

def evaluate_agent(model_path, data_path):
    """Carrega um modelo treinado e avalia a sua performance em dados de teste."""

    # 1. Carregar Configurações e Dados de Avaliação
    config = load_config('configs/config-drl.ini')
    try:
        loader = DataLoader(data_path, config.get('DATA', 'TIMEFRAME'), config)
        df = loader.get_data()
        if df is None:
            raise ValueError("O DataLoader retornou None.")
    except Exception as e:
        logging.error(f"Erro ao carregar dados de avaliação: {e}")
        return

    # 2. Configurar Ambiente de Avaliação
    env = TradingEnv(df)

    # 3. Carregar Modelo
    if not os.path.exists(model_path):
        logging.error(f"Ficheiro do modelo não encontrado em: {model_path}")
        return
    model = SAC.load(model_path, env=env)
    logging.info(f"Modelo carregado de {model_path}")

    # 4. Executar Avaliação
    obs, _ = env.reset()
    done = False
    all_trades = []

    logging.info("A iniciar a avaliação do agente...")
    while not done:
        action, _states = model.predict(obs, deterministic=True)
        obs, reward, done, truncated, info = env.step(action)

        # Guardar trades para análise
        if 'trades' in info and info['trades']:
            all_trades.extend(info['trades'])

    logging.info("Avaliação concluída.")

    # 5. Calcular e Apresentar Métricas
    initial_balance = env.initial_balance
    # É preciso extrair os trades do ambiente após o loop
    final_trades = env.trades
    calculate_performance_metrics(final_trades, initial_balance)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", type=str, default="models/sac_trading_model_final.zip", help="Caminho para o modelo treinado")
    parser.add_argument("--data", type=str, default="BTC_USDT_1m_evaluation_data.csv", help="Caminho para os dados de avaliação")
    args = parser.parse_args()

    evaluate_agent(model_path=args.model, data_path=args.data)
