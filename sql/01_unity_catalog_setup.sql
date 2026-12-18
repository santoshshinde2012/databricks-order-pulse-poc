-- Unity Catalog governance setup for Retail Order Pulse
-- Run with a catalog-owner or metastore-admin role on a Serverless SQL Warehouse.

CREATE CATALOG IF NOT EXISTS order_pulse
COMMENT 'Governed catalog for the Retail Order Pulse lakehouse POC.';

CREATE SCHEMA IF NOT EXISTS order_pulse.bronze
COMMENT 'Raw append-only ingested records and landing volumes.';

CREATE SCHEMA IF NOT EXISTS order_pulse.silver
COMMENT 'Conformed, deduplicated business entities maintained via AUTO CDC.';

CREATE SCHEMA IF NOT EXISTS order_pulse.gold
COMMENT 'Business-ready serving tables and semantic metric views.';

CREATE VOLUME IF NOT EXISTS order_pulse.bronze.landing
COMMENT 'Governed landing zone for synthetic checkout and courier JSONL files.';

CREATE OR REPLACE FUNCTION order_pulse.silver.mask_customer_email(email STRING)
RETURNS STRING
COMMENT 'Masks customer email addresses for users outside the pii_readers group.'
RETURN CASE
  WHEN is_account_group_member('pii_readers') THEN email
  ELSE CONCAT('***@', SPLIT(email, '@')[1])
END;

-- Role-based group grants (replace group names with your account identity groups)
-- GRANT USE CATALOG ON CATALOG order_pulse TO `analytics_readers`;
-- GRANT USE SCHEMA ON SCHEMA order_pulse.gold TO `analytics_readers`;
-- GRANT SELECT ON SCHEMA order_pulse.gold TO `analytics_readers`;
