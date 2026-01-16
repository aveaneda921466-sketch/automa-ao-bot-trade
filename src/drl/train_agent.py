# src/drl/train_agent.py

import argparse
import logging
import os
import torch
import json
from stable_baselines3 import SAC
from stable_baselines3.common.callbacks import CheckpointCallback
from stable_baselines3.common.monitor import Monitor

from src.utils.config import load_config
from src.drl.environment import TradingEnv
from src.utils.data_loader import DataLoader

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

def train_agent(config_path, model_savename):
    """Função principal para treinar o agente DRL."""

    # 1. Carregar Configurações
    config = load_config(config_path)
    if not config:
        logging.error(f"Falha ao carregar a configuração de {config_path}.")
        return

    # 2. Carregar Dados
    project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
    data_filename = config.get('DATA', 'FILENAME')
    data_path = os.path.join(project_root, data_filename)

    try:
        loader = DataLoader(data_path, config.get('DATA', 'TIMEFRAME'), config)
        df = loader.get_data()
        if df is None:
            raise ValueError("O DataLoader retornou None.")
    except Exception as e:
        logging.error(f"Erro ao carregar dados: {e}")
        return

    # 3. Configurar Ambiente
    env = TradingEnv(df)
    env = Monitor(env, "logs/drl_monitor.csv")

    # 4. Configurar e Treinar Agente
    drl_config = dict(config.items('DRL'))
    total_timesteps = int(drl_config.get('total_timesteps', 20000))
    policy = drl_config.get('policy', 'MlpPolicy')
    lr = float(drl_config.get('learning_rate', 0.0003))
    buffer_size = int(drl_config.get('buffer_size', 1000000))
    batch_size = int(drl_config.get('batch_size', 256))

    net_arch_str = drl_config.get('net_arch', '[256, 256]')
    net_arch = json.loads(net_arch_str.replace("'", "\""))
    policy_kwargs = dict(net_arch=net_arch)

    device = "cuda" if torch.cuda.is_available() else "cpu"
    logging.info(f"A utilizar o dispositivo: {device}")

    checkpoint_callback = CheckpointCallback(
        save_freq=10000,
        save_path='./models/',
        name_prefix=model_savename
    )

    model = SAC(
        policy,
        env,
        learning_rate=lr,
        buffer_size=buffer_size,
        batch_size=batch_size,
        policy_kwargs=policy_kwargs,
        verbose=1,
        device=device
    )

    logging.info("A iniciar o treino do agente...")
    model.learn(
        total_timesteps=total_timesteps,
        callback=checkpoint_callback,
        log_interval=10
    )
    logging.info("Treino concluído.")

    model.save(f"models/{model_savename}_final.zip")


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=str, default="configs/config-drl.ini", help="Caminho para o ficheiro de configuração")
    parser.add_argument("--savename", type=str, default="sac_trading_model", help="Nome base para guardar o modelo")
    args = parser.parse_args()
    train_agent(args.config, args.savename)
