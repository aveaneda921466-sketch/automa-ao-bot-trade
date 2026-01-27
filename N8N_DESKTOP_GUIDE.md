# Guia: Iniciando com n8n Desktop

O n8n Desktop é uma excelente forma de começar a automatizar sem custos de servidor. No entanto, existem alguns detalhes importantes para que ele funcione corretamente com a Nuvemshop e o AliExpress.

## 1. Instalação
Baixe a versão para o seu sistema operacional no site oficial do n8n: [n8n.io/desktop](https://n8n.io/desktop).

## 2. O Desafio dos Webhooks (O ponto mais importante!)
Como o n8n Desktop roda no seu computador pessoal, ele não tem um endereço de internet público por padrão. Isso significa que a Nuvemshop não consegue enviar dados para o seu computador a menos que você use um **Túnel**.

### Opção A: n8n Tunnel (Mais fácil)
O n8n já vem com um túnel integrado. Para ativá-lo:
1. Abra as configurações do n8n Desktop.
2. Procure por "Tunnel" e ative-o.
3. O n8n lhe dará uma URL (ex: `https://vitor-xyz.hooks.n8n.cloud`). **Esta é a URL que você usará nos webhooks da Nuvemshop.**

*Nota: O túnel do n8n pode mudar de endereço se você reiniciar o app muitas vezes. Para uso profissional futuro, recomendo um servidor em nuvem (ex: DigitalOcean, AWS) ou o n8n Cloud.*

### Opção B: ngrok (Mais estável)
Se o túnel nativo falhar, você pode usar o [ngrok](https://ngrok.com/).
1. Instale o ngrok.
2. Rode no terminal: `ngrok http 5678`.
3. Ele lhe dará uma URL `https`. Use-a como base para seus webhooks.

## 3. Vantagens e Limitações
- **Vantagem:** Grátis, fácil de testar, roda no seu hardware.
- **Limitação:** Se você desligar o computador ou fechar o app, as automações **param de funcionar**. Os pedidos que chegarem nesse período não serão processados automaticamente.

## 4. Dicas para Ativação
- **Mantenha o app aberto:** Durante o horário comercial, deixe o n8n Desktop rodando em segundo plano.
- **Credenciais:** Salve suas chaves de API do AliExpress e Nuvemshop no gerenciador de credenciais do n8n local.
- **Logs:** Como os dados ficam no seu computador, é muito importante usar o **Google Sheets Logger** (que configuramos no projeto) para ter um backup externo do que está acontecendo.

## 5. Próximo Passo: Nuvem no Futuro
Quando sua loja começar a ter muitos pedidos diários, o ideal é migrar esses mesmos arquivos `.json` para uma instância do n8n em um servidor (VPS), para que ele funcione 24h por dia.
