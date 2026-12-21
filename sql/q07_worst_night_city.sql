-- Q7: Which city has the most negative contribution margin per night order (since launch)?
SELECT
    city,
    COUNT(*) AS night_delivered_orders,
    ROUND(AVG(cm_pre_night_cost), 2) AS cm_pre_per_order_inr,
    ROUND(AVG(night_store_cost_applied), 2) AS night_store_cost_per_order_inr,
    ROUND(AVG(cm_post_night_cost), 2) AS cm_post_per_order_inr,
    ROUND(SUM(cm_post_night_cost), 2) AS cm_post_total_inr
FROM orders_econ
WHERE is_delivered = TRUE
  AND is_night = TRUE
  AND order_date_ist >= DATE '2026-09-28'
GROUP BY city
ORDER BY cm_post_per_order_inr ASC;
