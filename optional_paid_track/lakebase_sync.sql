-- Optional Track: Lakebase Synced Table & Operational Write Table
-- Verified live on Databricks Free Edition with the Lakebase project order-pulse-lakebase (Postgres 18).
-- 1. Create a Lakebase Postgres project with scale-to-zero enabled.
-- 2. Synced Tables offer two modes on Free Edition: On-demand and Continuous.
--    A table with Unity Catalog row filters or column masks cannot be synced.
--    workspace.order_pulse_gold.fulfilled_orders carries the customer_email column mask,
--    so syncing it directly is rejected. Keep the mask on fulfilled_orders and sync a
--    separate serving projection without row filters or column masks (read-only in Postgres).
-- 3. Create a separate writable operational table in Postgres for live customer delivery notes.
--    This table was created, one note was inserted, and the query returned that note.

CREATE TABLE IF NOT EXISTS customer_delivery_notes (
  note_id BIGSERIAL PRIMARY KEY,
  order_id TEXT NOT NULL,
  delivery_instruction TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
