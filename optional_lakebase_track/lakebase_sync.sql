-- Optional Lakebase Track: serving projection for Synced Tables and an operational write table
-- The Lakebase project order-pulse-lakebase (Postgres 18) and the delivery notes table were verified live on Databricks Free Edition.

-- Part A: Unity Catalog (run in the Databricks SQL Editor, after the pipeline and sql/02)
--
-- Synced Tables offer two modes on Free Edition: On-demand and Continuous.
-- A table with Unity Catalog row filters or column masks cannot be synced.
-- workspace.order_pulse_gold.fulfilled_orders carries the customer_email column mask,
-- so syncing it directly is rejected. Keep the mask on fulfilled_orders and sync the
-- separate serving table below, which leaves out customer_email and has no mask.
-- A table is used instead of a view, so no mask from the source table can carry over.

CREATE OR REPLACE TABLE workspace.order_pulse_gold.fulfilled_orders_serving
COMMENT 'Non-masked serving copy of fulfilled_orders without customer_email, used as the source for the Lakebase synced table.'
AS
SELECT
  order_id,
  customer_id,
  region,
  status,
  gross_amount,
  discount_amount,
  net_amount,
  carrier,
  shipment_milestone,
  delivery_hours
FROM workspace.order_pulse_gold.fulfilled_orders;

-- Check the serving table: expect 25 rows and no customer_email column.
SELECT COUNT(*) AS serving_rows
FROM workspace.order_pulse_gold.fulfilled_orders_serving;

DESCRIBE TABLE workspace.order_pulse_gold.fulfilled_orders_serving;

-- Create the synced table in the Lakebase UI:
-- 1. Open the Lakebase project order-pulse-lakebase and create a synced table.
-- 2. Choose workspace.order_pulse_gold.fulfilled_orders_serving as the source.
-- 3. Choose the sync mode: On-demand or Continuous.
-- 4. Use order_id as the primary key.
-- 5. Query the synced table in the Lakebase SQL Editor. It is read-only in Postgres.

-- Part B: Lakebase Postgres (run in the Lakebase SQL Editor)
--
-- A separate writable operational table for live customer delivery notes.
-- This table was created, one note was inserted, and the query returned that note,
-- as shown in docs/results/04-lakebase-compute.png. The insert is idempotent:
-- running it again keeps the first note for the same order.

CREATE TABLE IF NOT EXISTS customer_delivery_notes (
  order_id TEXT PRIMARY KEY,
  customer_note TEXT NOT NULL,
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

INSERT INTO customer_delivery_notes (order_id, customer_note)
VALUES ('ORD-00001', 'Leave package at front gate')
ON CONFLICT (order_id) DO NOTHING;

SELECT order_id, customer_note, updated_at
FROM customer_delivery_notes
ORDER BY order_id;
