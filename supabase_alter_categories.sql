-- SQL script to enhance the aliexpress_categories table for the Scouting Bot.
-- This adds a timestamp column to track when a category was last processed.

ALTER TABLE public.aliexpress_categories
ADD COLUMN IF NOT EXISTS last_scouted_at TIMESTAMP WITH TIME ZONE;

COMMENT ON COLUMN public.aliexpress_categories.last_scouted_at IS 'Timestamp of when the Scouting Bot last processed this category.';
