# utils/config.py

import configparser
import os

def load_config(filename='config.ini'):
    """
    Carrega as configurações de um ficheiro .ini localizado na raiz do projeto.
    """
    # Constrói um caminho absoluto para a raiz do projeto
    project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
    config_path = os.path.join(project_root, filename)

    if not os.path.exists(config_path):
        # Fallback para o caso de o script ser executado da raiz
        config_path = os.path.abspath(filename)
        if not os.path.exists(config_path):
            raise FileNotFoundError(f"O ficheiro de configuração '{filename}' não foi encontrado em '{project_root}' ou no diretório atual.")

    config = configparser.ConfigParser(interpolation=None)
    config.read(config_path)
    return config