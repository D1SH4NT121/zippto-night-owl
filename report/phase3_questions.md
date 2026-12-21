# Phase 3: The 12 Business Questions (DuckDB Verified)

Definitions (from `questions.md`): **Night** = `00:00–04:00 IST` | **Since launch** = `>= 2026-09-28 00:00 IST` | **Delivered orders only** (except Q10–Q11 which audit raw `orders.csv`).

| # | Question | SQL File | Answer | One-Line Interpretation |
|---:|---|---|---|---|
| 1 | Delivered orders after cleaning (all 16 weeks) | `sql/q01_delivered_orders.sql` | 316,981 delivered orders | Excludes 8,661 cancelled orders, 10,005 refund rows, 900 test orders, and 3,702 duplicate rows. |
| 2 | Net GMV (GMV - refunds) by city since launch, ranked | `sql/q02_net_gmv_by_city.sql` | #1 Bengaluru: ₹32,123,771.74; #2 Mumbai: ₹29,164,027.49; #3 Gurugram: ₹17,017,372.66; #4 Hyderabad: ₹16,815,852.52 | Bengaluru leads since launch, followed closely by Mumbai; Gurugram and Hyderabad are ~half their size. |
| 3 | Share of orders since launch that are night orders (%) | `sql/q03_night_share_pct.sql` | 16.89% (29,343 of 173,726 delivered) | Nearly 1 in 6 delivered orders since launch arrives between 00:00 and 04:00 IST. |
| 4 | AOV (GMV) of night and day orders since launch | `sql/q04_aov_since_launch.sql` | Night: ₹475.08 | Day: ₹575.30 | Night baskets are ~₹100 smaller than daytime baskets, compressing goods margin before fixed costs. |
| 5 | On-time % (<= promised min) night vs day since launch | `sql/q05_on_time_pct.sql` | Night: 80.31% | Day: 66.58% | Night beats day on-time %, largely because night promises 15 minutes vs 10 minutes in the day. |
| 6 | Contribution margin/order night vs day since launch | `sql/q06_cm_per_order_since_launch.sql` | Night: ₹-24.36/order (pre-fixed +₹45.87) | Day: ₹94.88/order | Night covers variable costs (+₹45.87) but ₹70.23/order of fixed store cost pushes it to -₹24.36/order. |
| 7 | City with most negative CM per night order | `sql/q07_worst_night_city.sql` | Hyderabad (₹-54.67/order; total ₹-276,700.42) | Lowest night order volume spreads the same ₹515,200 fixed store cost over the fewest deliveries. |
| 8 | Night repeat rate (>=2 delivered night orders since launch) | `sql/q08_night_repeat_rate.sql` | 85.72% (7,687 of 8,968 night customers) | More than 5 in 6 customers who try night delivery reorder at night within 8 weeks. |
| 9 | Refund rate (refunded GMV % of GMV) night vs day since launch | `sql/q09_refund_rate_since_launch.sql` | Night: 2.72% | Day: 1.81% | Night refunds take a ~50% larger bite out of GMV than day, hurting already-thin night margins. |
| 10 | Duplicate order rows removed | `sql/q10_duplicates_removed.sql` | 3,702 total (1,133 exact + 2,569 partial/cross-source) | Exact duplicates removed first; remaining duplicate order_ids matched 100% after city & IST fixes. |
| 11 | Raw rows with timestamps stamped in UTC | `sql/q11_raw_utc_rows.sql` | 102,224 raw rows (30.04% of 340,249; 102,044 after exact dedup) | All legacy_pos rows end in 'Z' (UTC); converting to IST eliminates false pre-launch night orders. |
| 12 | Experiment: night delivered orders/assigned user & % lift | `sql/q12_experiment_night_orders.sql` | free_delivery: 0.7467 | control: 0.6501 | Lift: +14.85% | Cumulative 8-week lift looks attractive (+14.85%), but weekly analysis shows it decayed to ~0% by W8. |

## SQL Queries Used

### Q1: Delivered orders after cleaning (all 16 weeks) (`sql/q01_delivered_orders.sql`)
```sql
-- Q1: How many delivered orders are there after cleaning (all 16 weeks)?
SELECT
    COUNT(*) AS delivered_orders_all_16_weeks
FROM orders_econ
WHERE is_delivered = TRUE;
```

### Q2: Net GMV (GMV - refunds) by city since launch, ranked (`sql/q02_net_gmv_by_city.sql`)
```sql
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
```

### Q3: Share of orders since launch that are night orders (%) (`sql/q03_night_share_pct.sql`)
```sql
-- Q3: What share of orders since launch are night orders (%)?
-- Delivered orders only; Night = 00:00-04:00 IST.
SELECT
    SUM(CASE WHEN is_night THEN 1 ELSE 0 END) AS night_delivered_orders,
    COUNT(*) AS total_delivered_orders,
    ROUND(100.0 * SUM(CASE WHEN is_night THEN 1 ELSE 0 END) / COUNT(*), 2) AS night_share_pct
FROM orders_econ
WHERE is_delivered = TRUE
  AND order_date_ist >= DATE '2026-09-28';
```

### Q4: AOV (GMV) of night and day orders since launch (`sql/q04_aov_since_launch.sql`)
```sql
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
```

### Q5: On-time % (<= promised min) night vs day since launch (`sql/q05_on_time_pct.sql`)
```sql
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
```

### Q6: Contribution margin/order night vs day since launch (`sql/q06_cm_per_order_since_launch.sql`)
```sql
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
```

### Q7: City with most negative CM per night order (`sql/q07_worst_night_city.sql`)
```sql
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
```

### Q8: Night repeat rate (>=2 delivered night orders since launch) (`sql/q08_night_repeat_rate.sql`)
```sql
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
```

### Q9: Refund rate (refunded GMV % of GMV) night vs day since launch (`sql/q09_refund_rate_since_launch.sql`)
```sql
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
```

### Q10: Duplicate order rows removed (`sql/q10_duplicates_removed.sql`)
```sql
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
```

### Q11: Raw rows with timestamps stamped in UTC (`sql/q11_raw_utc_rows.sql`)
```sql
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
```

### Q12: Experiment: night delivered orders/assigned user & % lift (`sql/q12_experiment_night_orders.sql`)
```sql
-- Q12: Experiment — night delivered orders per assigned user (free_delivery vs control) since launch, and % lift.
WITH assigned AS (
    SELECT
        experiment_group,
        COUNT(*) AS assigned_users
    FROM experiment_clean
    GROUP BY experiment_group
),
night_orders AS (
    SELECT
        experiment_group,
        COUNT(*) AS night_delivered_orders
    FROM orders_econ
    WHERE is_delivered = TRUE
      AND is_night = TRUE
      AND order_date_ist >= DATE '2026-09-28'
    GROUP BY experiment_group
),
joined AS (
    SELECT
        a.experiment_group,
        a.assigned_users,
        COALESCE(n.night_delivered_orders, 0) AS night_delivered_orders,
        1.0 * COALESCE(n.night_delivered_orders, 0) / a.assigned_users AS orders_per_user
    FROM assigned a
    LEFT JOIN night_orders n USING (experiment_group)
)
SELECT
    experiment_group,
    assigned_users,
    night_delivered_orders,
    ROUND(orders_per_user, 4) AS night_orders_per_assigned_user,
    ROUND(
        100.0 * (
            orders_per_user
            / MAX(CASE WHEN experiment_group = 'control' THEN orders_per_user END) OVER ()
            - 1.0
        ),
        2
    ) AS pct_lift_vs_control
FROM joined
ORDER BY experiment_group DESC;
```
