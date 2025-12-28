# api/server.py

from flask import Flask, request, jsonify
import redis
import os
import logging
import json

app = Flask(__name__)

# Configura o logging
logging.basicConfig(level=logging.INFO)

# Conecta ao Redis
redis_host = os.getenv('REDIS_HOST', 'localhost')
try:
    r = redis.Redis(host=redis_host, port=6379, decode_responses=True)
    r.ping()
    logging.info(f"API conectada ao Redis em {redis_host}.")
except redis.exceptions.ConnectionError as e:
    logging.error(f"API não conseguiu conectar ao Redis: {e}")
    r = None

# Chave do Redis para o sentimento
SENTIMENT_KEY = "market_sentiment"

@app.route('/sentiment', methods=['POST'])
def set_sentiment():
    """
    Endpoint para definir o sentimento de mercado (BULLISH, BEARISH, NEUTRAL).
    """
    if not r:
        return jsonify({"error": "Não foi possível conectar ao Redis"}), 503

    data = request.get_json()
    if not data or 'sentiment' not in data:
        return jsonify({"error": "Payload inválido. O campo 'sentiment' é obrigatório."}), 400

    sentiment = data['sentiment'].upper()
    allowed_sentiments = ['BULLISH', 'BEARISH', 'NEUTRAL']

    if sentiment not in allowed_sentiments:
        return jsonify({"error": f"Sentimento inválido. Use um de: {allowed_sentiments}"}), 400

    try:
        r.set(SENTIMENT_KEY, sentiment)
        logging.info(f"Sentimento de mercado atualizado para: {sentiment}")
        return jsonify({"status": "success", "sentiment": sentiment}), 200
    except Exception as e:
        logging.error(f"Erro ao definir o sentimento no Redis: {e}")
        return jsonify({"error": "Erro interno do servidor"}), 500

@app.route('/sentiment', methods=['GET'])
def get_sentiment():
    """
    Endpoint para obter o sentimento de mercado atual.
    """
    if not r:
        return jsonify({"error": "Não foi possível conectar ao Redis"}), 503

    try:
        sentiment = r.get(SENTIMENT_KEY)
        if sentiment is None:
            sentiment = 'NEUTRAL' # Valor padrão
        return jsonify({"sentiment": sentiment}), 200
    except Exception as e:
        logging.error(f"Erro ao obter o sentimento do Redis: {e}")
        return jsonify({"error": "Erro interno do servidor"}), 500

GUARDIAN_STATUS_KEY = "guardian_status"

@app.route('/guardian/status', methods=['GET'])
def get_guardian_status():
    """
    Endpoint para obter o estado atual do módulo Guardian.
    """
    if not r:
        return jsonify({"error": "Não foi possível conectar ao Redis"}), 503

    try:
        status_json = r.get(GUARDIAN_STATUS_KEY)
        if status_json is None:
            return jsonify({"status": "NOT_AVAILABLE"}), 404

        return jsonify(json.loads(status_json)), 200
    except Exception as e:
        logging.error(f"Erro ao obter o estado do Guardian do Redis: {e}")
        return jsonify({"error": "Erro interno do servidor"}), 500

if __name__ == '__main__':
    # 'debug=True' não é recomendado para produção
    app.run(host='0.0.0.0', port=5001, debug=False)