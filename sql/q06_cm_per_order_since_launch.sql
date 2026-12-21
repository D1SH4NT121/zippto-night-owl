-- Q6: Contribution margin per delivered order for night and day since launch.
-- Primary rule: net_rev = 0.22*(gmv - discount - |refund|) + delivery_fee; rider + pkg (Rs 7);
-- night store fixed cost (Rs 2,300 * 16 * 56 = Rs 2,060,800 incl. 0-order nights) spread over delivered night orders.
SELECT
    CASE WHEN is_night THEN 'Night (00-04 IST)' ELSE 'Day (06-00 IST)' END AS daypart,
    COUNT(*) AS delivered_orders,
    ROUND(AVG(cm_pre_night_cost), 2) AS cm_pre_per_order_inr,
    ROUND(AVG(night_store_cost_applied), 2) AS night_store_cost_per_order_inr,
    ROUND(AVG(cm_post_night_cost), 2) AS cm_post_per_order_inr,
    ROUND(SUM(cm_post_night_cost), 2) AS cm_post_total_inr
FROM orders_econ
WHERE is_delivered = TRUE
  AND order_date_ist >= DATE '2026-09-28'
GROUP BY daypart
ORDER BY daypart DESC;
