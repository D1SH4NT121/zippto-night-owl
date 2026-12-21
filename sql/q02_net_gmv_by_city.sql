-- Q2: What is the net GMV (GMV minus refunds) by city since launch? Rank the cities.
SELECT
    RANK() OVER (ORDER BY SUM(net_gmv_canon) DESC) AS city_rank,
    city,
    COUNT(*) AS delivered_orders,
    ROUND(SUM(gross_gmv_canon), 2) AS gross_gmv_inr,
    ROUND(SUM(refund_gmv), 2) AS refund_gmv_inr,
    ROUND(SUM(net_gmv_canon), 2) AS net_gmv_inr
FROM orders_econ
WHERE is_delivered = TRUE
  AND order_date_ist >= DATE '2026-09-28'
GROUP BY city
ORDER BY city_rank;
