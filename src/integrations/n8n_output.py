# src/integrations/n8n_output.py

import requests
import logging
import json
import asyncio

async def enviar_sinal_n8n(sinal, config):
    """
    Formata um payload JSON com os detalhes do sinal e envia para o webhook do N8N.
    Esta função agora é assíncrona.
    """
    webhook_url = config.get('N8N', 'WEBHOOK_URL', fallback=None)

    if not webhook_url or webhook_url == 'your_n8n_webhook_url':
        logging.info("URL do webhook N8N não configurada. O sinal não será enviado.")
        return

    # O dicionário 'sinal' já contém todos os dados necessários.
    # Apenas garantimos que o formato é limpo.
    payload = {
        "signal_type": sinal.get('side'),
        "symbol": sinal.get('symbol'),
        "entry_price": sinal.get('entry_price'),
        "confidence": sinal.get('confidence'),
        "confluences": sinal.get('confluences', {})
    }

    headers = {'Content-Type': 'application/json'}

    try:
        # Usaremos uma biblioteca http assíncrona no futuro se necessário,
        # mas para este caso, executar num executor para não bloquear é suficiente.
        loop = asyncio.get_running_loop()

        def http_post():
            return requests.post(webhook_url, data=json.dumps(payload, default=str), headers=headers, timeout=10)

        response = await loop.run_in_executor(None, http_post)

        if response.status_code == 200:
            logging.info(f"Sinal de {sinal.get('side')} para {sinal.get('symbol')} enviado com sucesso para o N8N.")
        else:
            logging.error(f"Falha ao enviar sinal para o N8N. Status: {response.status_code}, Resposta: {response.text}")

    except Exception as e:
        logging.error(f"Erro ao enviar sinal para o N8N: {e}", exc_info=True)