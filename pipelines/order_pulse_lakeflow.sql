-- Lakeflow Spark Declarative Pipeline for Retail Order Pulse
-- Medallion pattern: Bronze (Auto Loader) -> Silver (AUTO CDC + Expectations) -> Gold (Materialized View)
-- Defaults to the Databricks Free Edition catalog "workspace".
-- On a paid workspace, replace the catalog name "workspace" with your own catalog.

CREATE OR REFRESH STREAMING TABLE workspace.order_pulse_bronze.orders_raw
COMMENT 'Raw append-only checkout order events ingested from the landing volume.'
AS
SELECT
  *,
  current_timestamp() AS ingested_at
FROM STREAM read_files(
  '/Volumes/workspace/order_pulse_bronze/landing/orders_raw*.jsonl',
  format => 'json',
  schemaHints => 'order_id STRING, customer_id STRING, customer_email STRING, region STRING, status STRING, gross_amount DOUBLE, discount_amount DOUBLE, net_amount DOUBLE, updated_at_epoch BIGINT, operation STRING'
);

CREATE OR REFRESH STREAMING TABLE workspace.order_pulse_bronze.courier_updates_raw
COMMENT 'Raw courier shipment milestones with schema evolution rescued automatically.'
AS
SELECT
  *,
  current_timestamp() AS ingested_at
FROM STREAM read_files(
  '/Volumes/workspace/order_pulse_bronze/landing/courier_updates*.jsonl',
  format => 'json',
  rescuedDataColumn => '_rescued_data'
);

CREATE OR REFRESH STREAMING TABLE workspace.order_pulse_silver.orders_quarantine
COMMENT 'Invalid order records isolated before reaching Silver entities.'
AS
SELECT
  *,
  CASE
    WHEN net_amount < 0 OR gross_amount < 0 THEN 'negative_amount'
    WHEN customer_id IS NULL OR trim(customer_id) = '' THEN 'missing_customer_id'
    ELSE 'unknown_rule'
  END AS quarantine_reason
FROM STREAM(workspace.order_pulse_bronze.orders_raw)
WHERE net_amount < 0
   OR gross_amount < 0
   OR customer_id IS NULL
   OR trim(customer_id) = '';

CREATE OR REFRESH STREAMING TABLE workspace.order_pulse_silver.orders_validated (
  CONSTRAINT valid_customer_id EXPECT (customer_id IS NOT NULL AND trim(customer_id) != '') ON VIOLATION DROP ROW,
  CONSTRAINT positive_totals EXPECT (gross_amount >= 0 AND net_amount >= 0) ON VIOLATION DROP ROW
)
COMMENT 'Validated checkout order stream ready for AUTO CDC sequencing.'
AS
SELECT *
FROM STREAM(workspace.order_pulse_bronze.orders_raw);

CREATE OR REFRESH STREAMING TABLE workspace.order_pulse_silver.orders_current
COMMENT 'Deduplicated current order state sequenced by updated_at_epoch via AUTO CDC.';

CREATE FLOW orders_cdc_flow AS
AUTO CDC INTO workspace.order_pulse_silver.orders_current
FROM STREAM(workspace.order_pulse_silver.orders_validated)
KEYS (order_id)
SEQUENCE BY updated_at_epoch
COLUMNS * EXCEPT (ingested_at)
STORED AS SCD TYPE 1;

-- The column mask is declared on the materialized view itself, as Databricks recommends
-- for pipeline-managed tables. The stored value stays unchanged, and the mask is applied
-- whenever the column is queried, based on the group membership of the reader.
CREATE OR REFRESH MATERIALIZED VIEW workspace.order_pulse_gold.fulfilled_orders (
  order_id STRING,
  customer_id STRING,
  customer_email STRING MASK workspace.order_pulse_silver.mask_customer_email,
  region STRING,
  status STRING,
  gross_amount DOUBLE,
  discount_amount DOUBLE,
  net_amount DOUBLE,
  carrier STRING,
  shipment_milestone STRING,
  delivery_hours DOUBLE
)
COMMENT 'Business-ready serving contract at one row per order joining courier delivery metrics.'
AS
SELECT
  o.order_id,
  o.customer_id,
  o.customer_email,
  o.region,
  o.status,
  o.gross_amount,
  o.discount_amount,
  o.net_amount,
  c.carrier,
  c.milestone AS shipment_milestone,
  c.delivery_hours
FROM workspace.order_pulse_silver.orders_current AS o
LEFT JOIN workspace.order_pulse_bronze.courier_updates_raw AS c
  ON o.order_id = c.order_id;
