-- Unity Catalog Metric View and Analytics Serving Queries
-- Define business measures once in Unity Catalog so SQL, AI/BI Dashboards, and Genie Agents agree.

-- Metric View definition (create via Catalog Explorer UI or SQL):
-- Source: order_pulse.gold.fulfilled_orders
-- Dimensions: region, status, carrier
-- Measures:
--   net_revenue: SUM(net_amount)
--   order_count: COUNT(DISTINCT order_id)
--   refund_rate: COUNT(DISTINCT CASE WHEN status = 'REFUNDED' THEN order_id END) / NULLIF(COUNT(DISTINCT order_id), 0)
--   avg_delivery_hours: AVG(delivery_hours)

-- Genie Agent setup checklist:
-- 1. Attach order_pulse.gold.fulfilled_orders and the Metric View.
-- 2. Keep column comments clear so Genie maps revenue and refund terms accurately.
-- 3. Share the curated Genie Agent to business users via Genie One.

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
FROM order_pulse.gold.fulfilled_orders
GROUP BY region
ORDER BY net_revenue DESC;
