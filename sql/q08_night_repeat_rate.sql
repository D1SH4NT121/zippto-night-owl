-- Q8: Night repeat rate: of customers with >= 1 delivered night order since launch, what % placed 2 or more?
WITH cust_night AS (
    SELECT
        customer_id,
        COUNT(*) AS night_delivered_orders
    FROM orders_econ
    WHERE is_delivered = TRUE
      AND is_night = TRUE
      AND order_date_ist >= DATE '2026-09-28'
    GROUP BY customer_id
)
SELECT
    COUNT(*) AS night_customers,
    SUM(CASE WHEN night_delivered_orders >= 2 THEN 1 ELSE 0 END) AS repeat_night_customers,
    ROUND(100.0 * SUM(CASE WHEN night_delivered_orders >= 2 THEN 1 ELSE 0 END) / COUNT(*), 2) AS night_repeat_rate_pct
FROM cust_night;
