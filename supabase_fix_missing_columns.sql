-- Fix script to add missing columns to nuvemshop_aliexpress_map
-- Run this if you already had an older version of the table.

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_name='nuvemshop_aliexpress_map' AND column_name='price_multiplier') THEN
        ALTER TABLE nuvemshop_aliexpress_map ADD COLUMN price_multiplier DECIMAL(10, 2) DEFAULT 1.0;
    END IF;

    IF NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_name='nuvemshop_aliexpress_map' AND column_name='status') THEN
        ALTER TABLE nuvemshop_aliexpress_map ADD COLUMN status TEXT DEFAULT 'active';
    END IF;

    IF NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_name='nuvemshop_aliexpress_map' AND column_name='last_synced_at') THEN
        ALTER TABLE nuvemshop_aliexpress_map ADD COLUMN last_synced_at TIMESTAMP WITH TIME ZONE;
    END IF;

    IF NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_name='nuvemshop_aliexpress_map' AND column_name='nuvemshop_product_id') THEN
        ALTER TABLE nuvemshop_aliexpress_map ADD COLUMN nuvemshop_product_id BIGINT;
    END IF;
END $$;

COMMENT ON COLUMN nuvemshop_aliexpress_map.price_multiplier IS 'The multiplier used to calculate the Nuvemshop price from the AliExpress price.';
COMMENT ON COLUMN nuvemshop_aliexpress_map.status IS 'Status of the mapping: active, inactive, out_of_stock';
