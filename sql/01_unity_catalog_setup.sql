-- Unity Catalog governance setup for Retail Order Pulse
-- Defaults to the Databricks Free Edition catalog "workspace" with three prefixed schemas.
-- On a paid workspace you may replace the catalog name "workspace" with your own catalog,
-- keeping the order_pulse_bronze, order_pulse_silver, and order_pulse_gold schema names.
-- Run on a Serverless SQL Warehouse.

-- The Free Edition "workspace" catalog already exists; this statement is only needed
-- when you point the POC at a custom catalog that you are allowed to create.
-- CREATE CATALOG IF NOT EXISTS workspace;

CREATE SCHEMA IF NOT EXISTS workspace.order_pulse_bronze
COMMENT 'Raw append-only ingested records and landing volumes.';

CREATE SCHEMA IF NOT EXISTS workspace.order_pulse_silver
COMMENT 'Conformed, deduplicated business entities maintained via AUTO CDC.';

CREATE SCHEMA IF NOT EXISTS workspace.order_pulse_gold
COMMENT 'Business-ready serving tables and semantic metric views.';

CREATE VOLUME IF NOT EXISTS workspace.order_pulse_bronze.landing
COMMENT 'Governed landing zone for synthetic checkout and courier JSONL files.';

CREATE OR REPLACE FUNCTION workspace.order_pulse_silver.mask_customer_email(email STRING)
RETURNS STRING
COMMENT 'Masks customer email addresses for users outside the pii_readers group.'
RETURN CASE
  WHEN is_account_group_member('pii_readers') THEN email
  ELSE CONCAT('***@', SPLIT(email, '@')[1])
END;

-- Role-based group grants (replace group names with your account identity groups)
-- GRANT USE SCHEMA ON SCHEMA workspace.order_pulse_gold TO `analytics_readers`;
-- GRANT SELECT ON SCHEMA workspace.order_pulse_gold TO `analytics_readers`;
