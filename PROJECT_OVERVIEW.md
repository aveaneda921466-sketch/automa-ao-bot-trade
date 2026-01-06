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
    - **Precificação Inteligente:** Calcula o preço de venda considerando o custo do produto, a taxa de câmbio em tempo real, os impostos de importação (Remessa Conforme) e a margem de lucro, todos configuráveis a partir da base de dados.
    - **Preços Psicológicos:** Arredonda o preço final para um valor psicologicamente apelativo (ex: 127.90).
    - Mapeia e transforma os dados do produto (imagens, variantes, etc.) para o formato da API da Nuvemshop.
    - Cria o produto na loja e guarda o mapeamento de IDs na base de dados.

- **Workflows de Sincronização e Rastreamento (Parent/Child):**
    - `n8n_sync_parent_workflow.json` / `n8n_sync_child_workflow.json`: Sincronizam o stock.
    - `n8n_tracking_parent_workflow.json` / `n8n_tracking_child_workflow.json`: Obtêm e atualizam os códigos de rastreamento.

- **Workflows de Suporte:**
    - `n8n_category_crawler_workflow.json`: Mapeia e armazena toda a árvore de categorias do AliExpress.
    - `n8n_notifications_workflow.json`: Centraliza todos os alertas e envia-os para o Telegram.
    - `n8n_supplier_health_check_workflow.json`: Monitoriza semanalmente a classificação dos fornecedores.

### B. Base de Dados Supabase (A Memória)
O Supabase serve como a "única fonte de verdade" para o estado da automação.

- **`automation_settings`:** Tabela de configurações que armazena regras de negócio (ex: margem de lucro), permitindo ajustes sem alterar os workflows.
- **`automation_logs`:** Armazena um "diário de bordo" de todas as ações importantes executadas pelos workflows, garantindo a observabilidade do sistema.
- **`nuvemshop_aliexpress_map`:** Tabela principal que mapeia os IDs dos produtos e variantes entre a Nuvemshop e o AliExpress.
- **`nuvemshop_aliexpress_orders_map`:** Tabela crucial que implementa a relação "um-para-muitos", ligando um único pedido da Nuvemshop a múltiplos pedidos do AliExpress.
- **`produtos_descobertos`:** Regista os produtos já analisados pelo "Bot Batedor" para evitar duplicatas.
- **`aliexpress_categories`:** Armazena a árvore de categorias do AliExpress.

### C. APIs Externas (As Ferramentas)
- **Nuvemshop API:** Para criar produtos e atualizar pedidos.
- **AliExpress Dropshipping API:** Para obter detalhes de produtos, criar pedidos e obter informações de envio.
- **Open Exchange Rates API:** Para obter taxas de câmbio em tempo real.
- **Telegram API:** Para o envio de notificações de alerta.

### D. Resiliência e Tolerância a Falhas
Para maximizar a autonomia, os workflows são desenhados para serem resilientes a falhas temporárias. As chamadas de API críticas (para o AliExpress, Nuvemshop e outros serviços externos) estão configuradas com uma política de **tentativas automáticas (retry)** com espera exponencial. Isto significa que, se uma API falhar por um problema momentâneo de rede, o sistema irá esperar e tentar novamente de forma inteligente antes de reportar um erro, recuperando-se automaticamente da maioria das instabilidades.

---

## 3. Guia de Implementação e Configuração

Para implementar esta solução, consulte o ficheiro `ACTIVATION_GUIDE.md`, que contém um guia passo a passo detalhado.

---

## 4. Manifesto de Ficheiros

- **`PROJECT_OVERVIEW.md`**: Este documento.
- **`ACTIVATION_GUIDE.md`**: Guia passo a passo para a configuração e ativação.
- **`n8n_workflow.json`**: Workflow principal para o processamento de pedidos da Nuvemshop.
- **`n8n_category_crawler_workflow.json`**: Mapeia e armazena as categorias do AliExpress.
- **`n8n_scouting_bot_workflow.json`**: Procura e valida novos produtos.
- **`n8n_importer_bot_workflow.json`**: Importa e precifica produtos na Nuvemshop.
- **`n8n_sync_parent_workflow.json`**: Inicia a sincronização de stock.
- **`n8n_sync_child_workflow.json`**: Executa a sincronização de stock.
- **`n8n_tracking_parent_workflow.json`**: Inicia a verificação de códigos de rastreamento.
- **`n8n_tracking_child_workflow.json`**: Executa a verificação e atualização de rastreamento.
- **`n8n_notifications_workflow.json`**: Central de alertas para o Telegram.
- **`n8n_supplier_health_check_workflow.json`**: Monitoriza a classificação dos fornecedores.
- **`supabase_*.sql`**: Scripts para a criação e alteração do esquema da base de dados.
