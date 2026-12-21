-- Q11: How many RAW rows have timestamps stamped in UTC?
-- Queries raw orders.csv directly (NOT deduplicated!) and also shows deduplicated count for comparison.
WITH raw_utc AS (
    SELECT
        COUNT(*) AS raw_total_rows,
        SUM(CASE WHEN TRIM(created_at) LIKE '%Z' THEN 1 ELSE 0 END) AS raw_utc_rows
    FROM orders_raw
),
dedup_utc AS (
    SELECT
        SUM(CASE WHEN TRIM(created_at) LIKE '%Z' THEN 1 ELSE 0 END) AS after_exact_dedup_utc_rows
    FROM (SELECT DISTINCT * FROM orders_raw)
)
SELECT
    r.raw_total_rows,
    r.raw_utc_rows,
    ROUND(100.0 * r.raw_utc_rows / r.raw_total_rows, 2) AS raw_utc_share_pct,
    d.after_exact_dedup_utc_rows
FROM raw_utc r
CROSS JOIN dedup_utc d;
