-- Adiciona a configuração para o tempo máximo de processamento de pedidos
INSERT INTO public.automation_settings (setting_key, setting_value, description)
VALUES ('max_processing_days', '5', 'Número máximo de dias que um fornecedor pode levar para despachar um pedido antes de ser sinalizado.')
ON CONFLICT (setting_key) DO NOTHING;
