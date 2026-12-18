-- Unity Catalog Metric View and Analytics Serving Queries
-- Define business measures once in Unity Catalog so SQL, AI/BI Dashboards, and Genie Agents agree.
-- Defaults to the Databricks Free Edition catalog "workspace".
-- On a paid workspace, replace the catalog name "workspace" with your own catalog.
--
-- Tip: import this file into the SQL Editor (or open it in the workspace) instead of
-- pasting it, so the YAML indentation of the metric view definition stays intact.

-- Metric View definition: dimensions region, status, carrier and measures
-- net_revenue, order_count, refund_rate, avg_delivery_hours.
CREATE OR REPLACE VIEW workspace.order_pulse_gold.order_pulse_metrics
WITH METRICS
LANGUAGE YAML
AS $$
version: 1.1
comment: "Semantic KPI layer for Retail Order Pulse."
source: workspace.order_pulse_gold.fulfilled_orders
fields:
  - name: region
    expr: region
  - name: status
    expr: status
  - name: carrier
    expr: carrier
measures:
  - name: net_revenue
    expr: SUM(net_amount)
  - name: order_count
    expr: COUNT(DISTINCT order_id)
  - name: refund_rate
    expr: COUNT(DISTINCT CASE WHEN status = 'REFUNDED' THEN order_id END) / NULLIF(COUNT(DISTINCT order_id), 0)
  - name: avg_delivery_hours
    expr: AVG(delivery_hours)
$$;

-- Query A: confirm the column mask on customer_email in the Gold serving contract.
-- Readers outside the pii_readers group see ***@example.invalid.
-- Query A2 shows the mask attached to the column.
SELECT order_id, customer_email, region, status
FROM workspace.order_pulse_gold.fulfilled_orders
ORDER BY order_id
LIMIT 10;

-- Query A2: show the mask attached to customer_email on the Gold materialized view.
DESCRIBE TABLE EXTENDED workspace.order_pulse_gold.fulfilled_orders;

-- Query B: regional KPIs computed directly from the Gold serving contract.
SELECT
  region,
  COUNT(DISTINCT order_id) AS order_count,
  ROUND(SUM(net_amount), 2) AS net_revenue,
  ROUND(
    100.0 * COUNT(DISTINCT CASE WHEN status = 'REFUNDED' THEN order_id END)
    / NULLIF(COUNT(DISTINCT order_id), 0),
    2
  ) AS refund_rate_pct,
  ROUND(AVG(delivery_hours), 1) AS avg_delivery_hours
FROM workspace.order_pulse_gold.fulfilled_orders
GROUP BY region
ORDER BY net_revenue DESC;

-- Query C: the same measures read from the Metric View, so SQL and Genie share one definition.
SELECT
  region,
  MEASURE(order_count) AS order_count,
  ROUND(MEASURE(net_revenue), 2) AS net_revenue,
  ROUND(100.0 * MEASURE(refund_rate), 2) AS refund_rate_pct,
  ROUND(MEASURE(avg_delivery_hours), 1) AS avg_delivery_hours
FROM workspace.order_pulse_gold.order_pulse_metrics
GROUP BY region
ORDER BY net_revenue DESC;

-- Genie Agent setup checklist:
-- 1. Attach workspace.order_pulse_gold.fulfilled_orders and workspace.order_pulse_gold.order_pulse_metrics.
-- 2. Keep column comments clear so Genie maps revenue and refund terms accurately.
-- 3. Share the curated Genie Agent to business users via Genie One.
