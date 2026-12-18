-- Optional Track: Lakebase Synced Table & Operational Write Table
-- Lakebase Postgres projects are reachable from Databricks Free Edition.
-- 1. Create a Lakebase Postgres project with scale-to-zero enabled.
-- 2. Configure a Triggered Synced Table from workspace.order_pulse_gold.fulfilled_orders into Postgres (read-only).
-- 3. Create a separate writable operational table in Postgres for live customer delivery notes:

CREATE TABLE IF NOT EXISTS customer_delivery_notes (
  note_id BIGSERIAL PRIMARY KEY,
  order_id TEXT NOT NULL,
  delivery_instruction TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
