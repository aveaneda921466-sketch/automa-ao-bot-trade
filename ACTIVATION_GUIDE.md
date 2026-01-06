# Guia de Ativação: Automação de Dropshipping com N8N

## 1. Visão Geral

Este guia fornece as instruções passo a passo para configurar e ativar a automação de dropshipping. Siga cada etapa cuidadosamente para garantir que o sistema funcione corretamente.

A ativação é um processo de 5 etapas:
1.  **Configurar a Base de Dados (Supabase)**
2.  **Configurar as Credenciais (N8N)**
3.  **Importar e Configurar os Workflows (N8N)**
4.  **Ativar os Workflows**
5.  **Executar os Testes Automatizados**

---

## Passo 1: Configuração da Base de Dados (Supabase)

A base de dados é a memória do seu sistema. Os passos a seguir irão criar e configurar todas as tabelas necessárias no seu projeto Supabase.

1.  Acesse o seu projeto no [Supabase](https://supabase.com/).
2.  No menu lateral, navegue até **SQL Editor**.
3.  Clique em **New query**.
4.  Copie o conteúdo de cada um dos seguintes ficheiros `.sql` do projeto, **um de cada vez e na ordem exata listada abaixo**, e cole na janela do SQL Editor. Após colar o conteúdo de um ficheiro, clique em **Run**.

    **Ordem de Execução:**
    1.  `supabase_schema_main_map.sql`
    2.  `supabase_schema_discovery.sql`
    3.  `supabase_schema_categories.sql`
    4.  `supabase_alter_categories.sql`
    5.  `supabase_schema_orders_map.sql`
    6.  `supabase_schema_settings.sql`
    7.  `supabase_schema_logs.sql`
    8.  `supabase_alter_orders_map.sql`
    9.  `supabase_alter_settings_risk.sql`

Ao final deste passo, você terá todas as tabelas e configurações na sua base de dados, prontas para serem usadas pelos workflows.

---

## Passo 1.5: Gerenciando as Regras de Negócio

Uma das melhorias deste sistema é a capacidade de gerenciar regras de negócio diretamente na base de dados, sem precisar editar os workflows.

1.  No Supabase, navegue até **Table Editor** no menu lateral.
2.  Selecione a tabela `automation_settings`.
3.  Você verá várias entradas que foram criadas pelos scripts SQL. As principais são:
    -   `profit_margin_multiplier`: O multiplicador aplicado sobre o preço de custo final.
    -   `safety_stock_buffer`: A quantidade de estoque subtraída do valor real para evitar sobrevendas.
    -   `import_tax_rate`: A taxa do Imposto de Importação (Remessa Conforme).
    -   `icms_tax_rate`: A alíquota do ICMS.
    -   `post_sale_coupon_code`: O código do cupom de desconto oferecido aos clientes após a entrega.
    -   `max_processing_days`: O número máximo de dias que um fornecedor pode levar para despachar um pedido antes de ser sinalizado como lento.
4.  Para alterar uma regra, simplesmente clique na célula `setting_value` correspondente, edite o valor e salve. A sua automação usará o novo valor na próxima vez que for executada.

---

## Passo 1.6: Consultando o Diário de Bordo (Logs)

O sistema agora possui um "diário de bordo" (`automation_logs`) que registra todas as ações importantes. Isso lhe dá total visibilidade sobre o que o robô está fazendo.

1.  No Supabase, navegue até **Table Editor** no menu lateral.
2.  Selecione a tabela `automation_logs`.
3.  Você verá uma lista cronológica de todas as atividades, como "Pedido recebido" ou "Produto importado com sucesso".
4.  Você pode usar o botão **Filter** para buscar por eventos específicos. Por exemplo, para ver tudo o que aconteceu com um pedido específico, você pode filtrar pelo ID do pedido no campo `metadata`.

---

## Passo 2: Configuração das Credenciais no N8N

Para que o N8N possa comunicar com os serviços externos (Supabase, AliExpress, etc.), você precisa guardar as suas chaves de API de forma segura no gestor de credenciais do N8N.

1.  Acesse o seu ambiente N8N.
2.  No menu lateral, vá para **Credentials**.
3.  Clique em **Add credential** e crie uma credencial para cada um dos seguintes serviços:

    -   **Supabase:**
        -   **Credential Type:** `Supabase`
        -   **Project URL:** O URL do seu projeto Supabase.
        -   **API Key:** A chave `anon` `public` do seu projeto.

    -   **AliExpress API:**
        -   **Credential Type:** `AliExpress`
        -   Insira as credenciais da sua conta de programador do AliExpress.

    -   **Nuvemshop API (Custom):**
        -   **Credential Type:** `Header Auth`
        -   **Name:** `Authentication`
        -   **Value:** `bearer {{ SEU_ACCESS_TOKEN }}`
        -   *Nota: Você precisará obter o `accessToken`, `storeId` e `userAgent` da sua loja Nuvemshop.*

    -   **OpenAI:**
        -   **Credential Type:** `OpenAI API`
        -   **API Key:** A sua chave de API secreta da OpenAI.

    -   **Telegram:**
        -   **Credential Type:** `Telegram`
        -   **Access Token:** O token de API do seu bot do Telegram.

---

## Passo 3: Importação e Configuração dos Workflows

Agora, importe todos os workflows para o N8N e conecte-os com as credenciais que você acabou de criar.

1.  No seu ambiente N8N, vá para **Workflows**.
2.  Para cada ficheiro `.json` no projeto, clique em **Import from File...** e selecione o ficheiro.
3.  Após importar, abra cada workflow e faça o seguinte:
    -   **Associe as Credenciais:** Encontre os nós que usam uma API (ex: nós do Supabase, AliExpress, HTTP Request para a Nuvemshop). Em cada um desses nós, selecione a credencial correspondente que você criou no Passo 2.
    -   **Conecte os Webhooks:** A comunicação entre workflows depende de webhooks. Siga esta ordem para conectá-los:
        1.  **Ative o workflow `n8n_notifications_workflow.json`**. Copie a sua "Production URL".
        2.  Nos **outros workflows**, encontre os nós que enviam alertas (ex: "Send Error Alert", "Send Trend Report", "Send Status Update Alert"). Cole a URL que você copiou no campo `URL` desses nós.
        3.  **Ative o workflow `n8n_importer_bot_workflow.json`**. Copie a sua "Production URL". Esta URL pode ser usada para acionar a importação de um produto manualmente ou a partir de sistemas externos, se necessário.

---

## Passo 4: Ativação Final

Depois que todas as configurações forem feitas, o último passo é ativar tudo.

1.  Na sua lista de workflows no N8N, ative o interruptor **Active** para **todos** os workflows que você importou, **exceto** `n8n_test_runner_workflow.json` e `n8n_dispute_manager_workflow.json`.
    -   O `n8n_dispute_manager_workflow.json` foi desenhado para ser acionado manualmente quando você precisar de ajuda para abrir uma disputa.

A partir deste momento, a sua automação está "ativa". Ela irá reagir a gatilhos (como um novo pedido na Nuvemshop) ou executar em horários agendados (como a busca diária por novos produtos).

---

## Passo 5: Executando os Testes Automatizados

O projeto inclui um "workflow de teste" (`n8n_test_runner_workflow.json`) que funciona como uma "rede de segurança". Ele simula um pedido real e verifica se o sistema o processa corretamente do início ao fim.

**É altamente recomendável executar este teste após a configuração inicial e sempre que fizer alguma alteração no futuro.**

### Configuração do Teste

1.  No N8N, abra o workflow principal `Nuvemshop Order Fulfillment (Multi-Supplier)`.
2.  O primeiro nó é o "Webhook Trigger". Copie a sua "Production URL".
3.  Agora, abra o workflow `Test Runner: Order Fulfillment`.
4.  Abra o nó "1. Execute Main Workflow" e cole a URL que você acabou de copiar no campo `URL`.
5.  Feche e salve o workflow de teste.

### Executando o Teste

1.  No workflow `Test Runner: Order Fulfillment`, clique em **Execute Workflow**.
2.  O teste irá levar cerca de 20-30 segundos para ser concluído.
3.  Ao final, o caminho da execução irá terminar em um de dois nós:
    -   **✅ TEST PASSED:** Significa que o pedido falso foi processado e os logs corretos foram encontrados no banco de dados. O sistema está saudável.
    -   **❌ TEST FAILED:** Significa que algo deu errado. Verifique os logs de execução para identificar o problema.
