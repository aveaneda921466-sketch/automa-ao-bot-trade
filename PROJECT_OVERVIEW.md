# Resumo Detalhado da Solução: Automação de Dropshipping com N8N

## 1. Visão Geral do Projeto

Este documento detalha a arquitetura e a implementação de um **sistema de gestão de e-commerce autónomo**, construído sobre a plataforma N8N. A solução evoluiu de uma simples automação de dropshipping para uma plataforma de negócio inteligente, integrando uma loja **Nuvemshop** com o **AliExpress**, utilizando uma base de dados **Supabase** como pilar central.

O sistema opera sobre **cinco domínios estratégicos**:
1.  **Inteligência de Mercado e Aquisição de Produtos:** Em vez de apenas encontrar produtos, o sistema agora identifica tendências de mercado emergentes usando IA, permitindo decisões de negócio estratégicas e a otimização do catálogo.
2.  **Operações de Loja e Precificação:** Automatiza o ciclo de vida completo do produto, desde o seu registo com preços inteligentes (considerando impostos e margens de lucro dinâmicas) até à sincronização de stock e preços.
3.  **Processamento de Pedidos:** Gere de forma autónoma os pedidos recebidos na Nuvemshop, orquestrando a compra junto de múltiplos fornecedores no AliExpress.
4.  **Pós-Venda e Retenção de Clientes:** Acompanha ativamente o estado de entrega dos pedidos, notifica o administrador sobre atualizações e facilita ações de retenção, como o envio de cupões de desconto.
5.  **Gestão de Risco e Saúde dos Fornecedores:** Monitoriza proativamente a qualidade dos fornecedores, a reputação das suas lojas e os tempos de processamento de pedidos, alertando sobre potenciais riscos para o negócio.

---

## 2. Arquitetura do Sistema

A solução é composta por três componentes principais que trabalham em conjunto:

### A. Workflows N8N (O Cérebro)
A lógica de negócio está encapsulada numa série de workflows modulares e interligados no N8N.

- **`n8n_scouting_bot_workflow.json` (Bot Batedor - Inteligência de Mercado):**
    - Acionado diariamente, analisa os produtos mais vendidos de uma categoria.
    - **Análise de Tendências com IA:** Utiliza a API da OpenAI para analisar o conjunto de produtos e identificar a tendência de mercado subjacente, o público-alvo e o melhor ângulo de marketing.
    - Em vez de importar produtos automaticamente, gera um **relatório de inteligência** para o administrador, permitindo uma tomada de decisão estratégica.

- **`n8n_importer_bot_workflow.json` (Bot Importador - Cadastro Inteligente):**
    - Acionado por um webhook (após aprovação do administrador).
    - **Geração de Conteúdo com IA:** Utiliza a OpenAI para criar descrições de produtos persuasivas e otimizadas para SEO.
    - **Precificação Inteligente:** Calcula o preço de venda considerando o custo, câmbio em tempo real, impostos de importação (Remessa Conforme) e margem de lucro, todos configuráveis a partir da base de dados.
    - Cria o produto na Nuvemshop e regista o mapeamento de IDs.

- **`n8n_workflow.json` (Processamento de Pedidos):**
    - Acionado por webhook quando um novo pedido pago é recebido.
    - **Lógica de Múltiplos Fornecedores:** Agrupa os itens do pedido por fornecedor e cria pedidos separados no AliExpress.
    - Valida e sanitiza os dados do cliente.

- **`n8n_post_sale_tracker_workflow.json` (Tracker de Pós-Venda):**
    - Acionado em intervalos de 6 horas, procura por pedidos não finalizados.
    - **Rastreamento Automático:** Consulta a API do AliExpress para obter o estado de envio mais recente.
    - **Notificações de Status:** Alerta o administrador sempre que o estado de um pedido muda.
    - **Ciclo de Retenção:** Quando um pedido é marcado como "entregue", alerta o administrador para enviar um cupom de desconto ao cliente.

- **`n8n_supplier_health_check_workflow.json` (Verificador de Saúde de Fornecedores):**
    - Acionado semanalmente, executa duas verificações paralelas:
    - **Monitorização de Reputação:** Verifica se a classificação das lojas dos fornecedores caiu abaixo de um limiar aceitável.
    - **Monitorização de Desempenho:** Verifica se existem pedidos pendentes de envio há mais tempo do que o máximo de dias configurado (`max_processing_days`), alertando sobre fornecedores lentos.

- **Workflows de Suporte:**
    - `n8n_dispute_manager_workflow.json`: Um workflow auxiliar acionado manualmente que recolhe toda a informação de um pedido e formata uma mensagem para ajudar o administrador a abrir uma disputa rapidamente.
    - `n8n_category_crawler_workflow.json`: Mapeia e armazena toda a árvore de categorias do AliExpress.
    - `n8n_notifications_workflow.json`: Centraliza todos os alertas e envia-os para o Telegram.
    - `n8n_sync_parent_workflow.json` / `n8n_sync_child_workflow.json`: Sincronizam o stock.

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
- **OpenAI API:** Para a geração de descrições de produtos persuasivas e conteúdo de marketing.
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
