-- Q4: What is the average order value (GMV) of night orders and of day orders since launch?
-- Delivered orders only; gross GMV shown (net AOV also reported for transparency).
SELECT
    CASE WHEN is_night THEN 'Night (00-04 IST)' ELSE 'Day (06-00 IST)' END AS daypart,
    COUNT(*) AS delivered_orders,
    ROUND(AVG(gross_gmv_canon), 2) AS aov_gross_inr,
    ROUND(AVG(net_gmv_canon), 2) AS aov_net_inr
FROM orders_econ
WHERE is_delivered = TRUE
  AND order_date_ist >= DATE '2026-09-28'
GROUP BY daypart
ORDER BY daypart DESC;
