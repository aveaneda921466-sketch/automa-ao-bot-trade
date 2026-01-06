-- Schema for a centralized settings table
-- This table stores key-value pairs for business logic, allowing for dynamic adjustments
-- without needing to edit and redeploy N8N workflows.

CREATE TABLE IF NOT EXISTS automation_settings (
    setting_key TEXT PRIMARY KEY,
    setting_value TEXT NOT NULL,
    description TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT timezone('utc'::text, now()) NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT timezone('utc'::text, now()) NOT NULL
);

COMMENT ON TABLE automation_settings IS 'Central repository for automation business logic settings.';
COMMENT ON COLUMN automation_settings.setting_key IS 'The unique name of the setting (e.g., "profit_margin").';
COMMENT ON COLUMN automation_settings.setting_value IS 'The value of the setting (e.g., "2.5"). Stored as text for flexibility.';
COMMENT ON COLUMN automation_settings.description IS 'A human-readable description of what the setting does.';

-- Insert default values to ensure the system has a baseline to work with
INSERT INTO automation_settings (setting_key, setting_value, description)
VALUES
    ('profit_margin_multiplier', '2.5', 'The multiplier applied to the cost price to calculate the final sale price.'),
    ('safety_stock_buffer', '5', 'The number of units to subtract from the real stock to avoid overselling.'),
    ('import_tax_rate', '0.20', 'The import tax rate for products under $50 (Remessa Conforme), e.g., 20%.'),
    ('icms_tax_rate', '0.17', 'The ICMS tax rate (e.g., 17%).')
ON CONFLICT (setting_key) DO NOTHING;
