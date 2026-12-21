-- Q9: Refund rate (refunded GMV as % of gross GMV) for night and for day delivered orders since launch.
SELECT
    CASE WHEN is_night THEN 'Night (00-04 IST)' ELSE 'Day (06-00 IST)' END AS daypart,
    COUNT(*) AS delivered_orders,
    SUM(CASE WHEN has_refund THEN 1 ELSE 0 END) AS refunded_orders,
    ROUND(SUM(gross_gmv_canon), 2) AS gross_gmv_inr,
    ROUND(SUM(-refund_gmv), 2) AS refunded_gmv_inr,
    ROUND(100.0 * SUM(-refund_gmv) / SUM(gross_gmv_canon), 2) AS refund_rate_gmv_pct
FROM orders_econ
WHERE is_delivered = TRUE
  AND order_date_ist >= DATE '2026-09-28'
GROUP BY daypart
ORDER BY daypart DESC;
