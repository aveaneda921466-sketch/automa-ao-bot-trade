-- Schema for storing the AliExpress category tree
-- This table will be populated by the "Category Crawler" N8N workflow.
-- It is designed to store the hierarchical category structure from AliExpress.

CREATE TABLE IF NOT EXISTS aliexpress_categories (
    category_id BIGINT PRIMARY KEY,
    parent_category_id BIGINT,
    category_name TEXT,
    is_leaf BOOLEAN,
    level INT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT timezone('utc'::text, now()) NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT timezone('utc'::text, now()) NOT NULL,

    CONSTRAINT fk_parent_category
      FOREIGN KEY(parent_category_id) 
	  REFERENCES aliexpress_categories(category_id)
);

COMMENT ON TABLE aliexpress_categories IS 'Stores the AliExpress category tree to be used by the Product Discovery Engine.';
COMMENT ON COLUMN aliexpress_categories.category_id IS 'The unique category ID from AliExpress.';
COMMENT ON COLUMN aliexpress_categories.parent_category_id IS 'The ID of the parent category, forming the hierarchy. NULL for root categories.';
COMMENT ON COLUMN aliexpress_categories.category_name IS 'The name of the category.';
COMMENT ON COLUMN aliexpress_categories.is_leaf IS 'True if this is a leaf category that can contain products.';
COMMENT ON COLUMN aliexpress_categories.level IS 'The depth of the category in the tree (e.g., 0 for root).';
