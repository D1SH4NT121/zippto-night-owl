-- Q3: What share of orders since launch are night orders (%)?
-- Delivered orders only; Night = 00:00-04:00 IST.
SELECT
    SUM(CASE WHEN is_night THEN 1 ELSE 0 END) AS night_delivered_orders,
    COUNT(*) AS total_delivered_orders,
    ROUND(100.0 * SUM(CASE WHEN is_night THEN 1 ELSE 0 END) / COUNT(*), 2) AS night_share_pct
FROM orders_econ
WHERE is_delivered = TRUE
  AND order_date_ist >= DATE '2026-09-28';
