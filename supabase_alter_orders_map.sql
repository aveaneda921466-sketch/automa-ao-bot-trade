-- Adiciona colunas para rastreamento de status na tabela de mapeamento de pedidos
ALTER TABLE public.nuvemshop_aliexpress_orders_map
ADD COLUMN IF NOT EXISTS last_tracking_status VARCHAR(255),
ADD COLUMN IF NOT EXISTS is_finished BOOLEAN DEFAULT FALSE;

-- Adiciona a configuração para o cupom de desconto de pós-venda
INSERT INTO public.automation_settings (setting_key, setting_value, description)
VALUES ('post_sale_coupon_code', 'OBRIGADO10', 'Cupom de 10% oferecido ao cliente após a entrega do pedido.')
ON CONFLICT (setting_key) DO NOTHING;
