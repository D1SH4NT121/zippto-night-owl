-- Q5: What is the on-time % (delivered within promised minutes) for night and for day orders since launch?
SELECT
    CASE WHEN is_night THEN 'Night (00-04 IST)' ELSE 'Day (06-00 IST)' END AS daypart,
    COUNT(*) AS delivered_orders,
    SUM(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END) AS on_time_orders,
    ROUND(100.0 * AVG(CASE WHEN delivered_minutes <= promised_minutes THEN 1.0 ELSE 0.0 END), 2) AS on_time_pct
FROM orders_econ
WHERE is_delivered = TRUE
  AND order_date_ist >= DATE '2026-09-28'
GROUP BY daypart
ORDER BY daypart DESC;
