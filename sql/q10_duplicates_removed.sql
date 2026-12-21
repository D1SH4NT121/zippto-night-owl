-- Q10: How many duplicate order rows did you remove?
-- Queries raw orders.csv directly so exact + partial/cross-source duplicates are both transparent.
WITH raw_counts AS (
    SELECT COUNT(*) AS raw_rows FROM orders_raw
),
exact_dedup AS (
    SELECT DISTINCT * FROM orders_raw
),
exact_stats AS (
    SELECT COUNT(*) AS rows_after_exact_dedup FROM exact_dedup
),
id_stats AS (
    SELECT COUNT(DISTINCT order_id) AS unique_order_ids FROM exact_dedup
)
SELECT
    r.raw_rows,
    r.raw_rows - e.rows_after_exact_dedup AS exact_duplicate_rows_removed,
    e.rows_after_exact_dedup - i.unique_order_ids AS partial_cross_source_dup_rows_removed,
    r.raw_rows - i.unique_order_ids AS total_duplicate_rows_removed,
    i.unique_order_ids
FROM raw_counts r
CROSS JOIN exact_stats e
CROSS JOIN id_stats i;
