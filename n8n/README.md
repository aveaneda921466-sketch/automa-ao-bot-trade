# Workflows N8N para o Bot de Trading

Esta pasta contém os templates JSON para os workflows do N8N que se integram com o bot de trading.

## Workflows

1.  **`execute_order_workflow.json`**:
    - **Função:** Recebe o sinal de trade do bot via webhook e executa uma ordem de mercado na OKX com os parâmetros de stop loss e take profit.
    - **Como Usar:**
        1.  No seu N8N, vá em `New > Import from File` e selecione este ficheiro.
        2.  No nó "Webhook", copie a URL de teste (ou de produção) e cole-a no seu ficheiro `config.ini` em `WEBHOOK_URL`.
        3.  No nó "OKX Place Order", selecione as suas credenciais da OKX (ou crie-as se ainda não o fez).
        4.  Ative o workflow.

2.  **`send_alert_workflow.json` (A ser criado):**
    - **Função:** Deverá ser acionado após a execução da ordem e enviar uma notificação formatada para o Telegram ou Whatsapp.

3.  **`daily_report_workflow.json` (A ser criado):**
    - **Função:** Deverá correr todos os dias a uma hora específica (usando o nó "Cron"), ler o ficheiro de trades (seja o `paper_trades.csv` ou os dados da exchange), calcular um resumo de performance diário e enviá-lo para o seu canal de preferência.

## Importante

- Estes ficheiros são **templates**. Os IDs dos nós e os URLs dos webhooks serão diferentes quando os importar para a sua instância.
- Certifique-se de que as suas credenciais da OKX no N8N estão configuradas corretamente e têm as permissões necessárias para o trading.