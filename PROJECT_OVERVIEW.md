# Resumo Detalhado da Solução: Automação de Dropshipping com N8N

## 1. Visão Geral do Projeto

Este documento detalha a arquitetura e a implementação de um sistema de automação de dropshipping de ponta a ponta, construído sobre a plataforma N8N. A solução foi desenhada para ser 100% autónoma, integrando uma loja **Nuvemshop** com a API de Dropshipping do **AliExpress**, utilizando uma base de dados **Supabase** (PostgreSQL) como pilar central para o mapeamento de dados e persistência de estado.

O sistema automatiza quatro áreas de negócio principais:
1.  **Descoberta e Importação de Produtos:** Encontra proativamente produtos de alto potencial no AliExpress e importa-os para a loja Nuvemshop.
2.  **Processamento de Pedidos:** Gere os pedidos recebidos na Nuvemshop, incluindo o manuseamento de múltiplos fornecedores.
3.  **Sincronização de Dados:** Mantém o stock e os preços dos produtos atualizados.
4.  **Monitorização e Alertas:** Supervisiona ativamente a saúde do sistema e a qualidade dos fornecedores, notificando sobre anomalias.

---

## 2. Arquitetura do Sistema

A solução é composta por três componentes principais que trabalham em conjunto:

### A. Workflows N8N (O Cérebro)
A lógica de negócio está encapsulada numa série de workflows modulares e interligados no N8N.

- **`n8n_workflow.json` (Processamento de Pedidos):**
    - Acionado por webhook quando um novo pedido pago é recebido da Nuvemshop.
    - **Lógica de Múltiplos Fornecedores:** Agrupa os itens do pedido por fornecedor do AliExpress e cria um pedido separado para cada um.
    - **Validação de Dados:** Sanitiza e valida os dados do cliente (morada, CPF) antes de os enviar para o AliExpress.
    - **Mapeamento:** Regista cada pedido criado na base de dados.

- **`n8n_scouting_bot_workflow.json` (Bot Batedor - Descoberta):**
    - Acionado diariamente, seleciona categorias de produtos que não são analisadas há muito tempo.
    - Procura os produtos mais vendidos ("campeões") no AliExpress que cumprem critérios de qualidade (classificação da loja > 4.5, stock > 50, etc.).
    - Verifica se o produto já foi descoberto para evitar trabalho duplicado.
    - Envia os produtos aprovados para o "Bot Importador".

- **`n8n_importer_bot_workflow.json` (Bot Importador - Cadastro):**
    - Acionado pelo "Bot Batedor".
    - **Preçificação Dinâmica:** Obtém a taxa de câmbio USD-BRL em tempo real e aplica uma margem de lucro configurável.
    - **Preços Psicológicos:** Arredonda o preço final para um valor psicologicamente apelativo (ex: 127.90).
    - Mapeia e transforma os dados do produto (imagens, variantes, etc.) para o formato da API da Nuvemshop.
    - Cria o produto na loja e guarda o mapeamento de IDs na base de dados.

- **Workflows de Sincronização e Rastreamento (Parent/Child):**
    - `n8n_sync_parent_workflow.json` / `n8n_sync_child_workflow.json`: Sincronizam o stock.
    - `n8n_tracking_parent_workflow.json` / `n8n_tracking_child_workflow.json`: Obtêm e atualizam os códigos de rastreamento.

- **Workflows de Suporte:**
    - `n8n_category_crawler_workflow.json`: Mapeia e armazena toda a árvore de categorias do AliExpress.
    - `n8n_notifications_workflow.json`: Centraliza todos os alertas e envia-os para o Telegram.
    - `n8n_sheets_logger_workflow.json` (Universal Logger): Centraliza todos os logs do sistema em abas separadas no Google Sheets (Descobertas e Pedidos).
    - `n8n_supplier_health_check_workflow.json`: Monitoriza semanalmente a classificação dos fornecedores.

### B. Base de Dados Supabase (A Memória)
O Supabase serve como a "única fonte de verdade" para o estado da automação.

- **`nuvemshop_aliexpress_map`:** Tabela principal que mapeia os IDs dos produtos e variantes entre a Nuvemshop e o AliExpress.
- **`nuvemshop_aliexpress_orders_map`:** Tabela crucial que implementa a relação "um-para-muitos", ligando um único pedido da Nuvemshop a múltiplos pedidos do AliExpress.
- **`produtos_descobertos`:** Regista os produtos já analisados pelo "Bot Batedor" para evitar duplicatas.
- **`aliexpress_categories`:** Armazena a árvore de categorias do AliExpress.

### C. APIs Externas (As Ferramentas)
- **Nuvemshop API:** Para criar produtos e atualizar pedidos.
- **AliExpress Dropshipping API:** Para obter detalhes de produtos, criar pedidos e obter informações de envio.
- **Open Exchange Rates API:** Para obter taxas de câmbio em tempo real.
- **Telegram API:** Para o envio de notificações de alerta.

---

## 3. Guia de Implementação e Configuração

Para implementar esta solução, são necessários os seguintes passos:

### Passo 1: Configuração da Base de Dados (Supabase)
1.  Crie um novo projeto no Supabase.
2.  Navegue até ao "SQL Editor".
3.  Execute o conteúdo dos seguintes ficheiros SQL, **nesta ordem**:
    1.  `supabase_schema_main_map.sql` (Cria a tabela `nuvemshop_aliexpress_map`).
    2.  `supabase_schema_discovery.sql` (Cria a tabela `produtos_descobertos`).
    3.  `supabase_schema_categories.sql` (Cria a tabela `aliexpress_categories`).
    4.  `supabase_alter_categories.sql` (Adiciona a coluna `last_scouted_at`).
    5.  `supabase_schema_orders_map.sql` (Cria a tabela `nuvemshop_aliexpress_orders_map`).

### Passo 2: Configuração das Credenciais no N8N
A segurança é um pilar desta arquitetura. **Nenhuma chave de API está "hardcoded" nos workflows.** É essencial configurar as seguintes credenciais no gestor de credenciais do N8N:

- **Supabase Credential:**
    - `Project URL` e `API Key (anon public)`.
- **AliExpress API Credential:**
    - Credenciais da sua conta de programador do AliExpress.
- **Nuvemshop API Credential (Custom):**
    - Crie uma credencial do tipo "Header Auth".
    - Adicione os campos: `accessToken`, `storeId`, `userAgent` e `url` (ex: `https://api.nuvemshop.com.br`).
- **Telegram Credential:**
    - O token de API do seu bot do Telegram.

### Passo 3: Importação e Configuração dos Workflows
1.  Importe todos os ficheiros `.json` para o seu ambiente N8N.
2.  **Associe as Credenciais:** Em cada workflow, localize os nós que acedem a APIs e associe a credencial correspondente.
3.  **Conecte os Webhooks (MAPEAMENTO CRUCIAL):**
    - **Notifications:** Ative o `n8n_notifications_workflow.json` e cole a URL do webhook nos nós "Send Error Alert" de todos os outros workflows.
    - **Universal Logger:** Ative o `n8n_sheets_logger_workflow.json` e cole a URL do webhook nos nós "Log to Google Sheets", "Log Success" e "Log Error" dos outros workflows.
    - **Scouting -> Importer:** Cole a URL do webhook do `n8n_importer_bot_workflow.json` no nó "8. Dispatch to Importer Bot" do `n8n_scouting_bot_workflow.json`.
    - **Order Processing:** Configure o Webhook Trigger do `n8n_workflow.json` no painel da Nuvemshop (URL de Pedido Criado).

### Passo 4: Ativação e Robusteza
Após a configuração, ative todos os workflows. O sistema conta com:
- **Retentativas Automáticas:** Em caso de falha de conexão com as APIs, o n8n tentará novamente 3 vezes com intervalo de 5 minutos.
- **Alertas em Tempo Real:** Qualquer erro persistente será enviado para o seu Telegram.
- **Marcação de Erro:** Se um pedido falhar no AliExpress, o pedido na Nuvemshop receberá uma nota de erro automaticamente.

*Dica: Veja o arquivo `N8N_DESKTOP_GUIDE.md` se estiver usando o n8n no seu computador.*

### Solução de Problemas Comuns
- **Erro 42703 (Coluna não existe):** Se você já tinha as tabelas criadas no Supabase antes desta atualização, execute o arquivo `supabase_fix_missing_columns.sql` no Editor SQL do Supabase para adicionar as novas colunas necessárias (`price_multiplier`, `status`, etc.).

---

## 4. Manifesto de Ficheiros

- **`PROJECT_OVERVIEW.md`**: Este documento.
- **`n8n_workflow.json`**: Workflow principal para o processamento de pedidos da Nuvemshop.
- **`n8n_category_crawler_workflow.json`**: Mapeia e armazena as categorias do AliExpress.
- **`n8n_scouting_bot_workflow.json`**: Procura e valida novos produtos.
- **`n8n_importer_bot_workflow.json`**: Importa e precifica produtos na Nuvemshop.
- **`n8n_sync_parent_workflow.json`**: Inicia a sincronização de stock.
- **`n8n_sync_child_workflow.json`**: Executa a sincronização de stock.
- **`n8n_tracking_parent_workflow.json`**: Inicia a verificação de códigos de rastreamento.
- **`n8n_tracking_child_workflow.json`**: Executa a verificação e atualização de rastreamento.
- **`n8n_notifications_workflow.json`**: Central de alertas para o Telegram.
- **`n8n_sheets_logger_workflow.json`**: Logger universal para Google Sheets.
- **`n8n_supplier_health_check_workflow.json`**: Monitoriza a classificação dos fornecedores.
- **`supabase_fix_missing_columns.sql`**: Script para corrigir tabelas antigas no Supabase.
- **`N8N_DESKTOP_GUIDE.md`**: Guia para uso local do n8n.
- **`supabase_*.sql`**: Scripts para a criação e alteração do esquema da base de dados.
