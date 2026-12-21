-- Phase 4: Customer-level experiment & store-level DiD verification queries (DuckDB SQL)
-- Views expected:
--   customer_panel -> data/processed/customer_experiment_panel.parquet (42,000 rows)
--   orders_econ    -> data/processed/orders_with_economics.parquet

-- 1. SRM & city balance counts
SELECT
    experiment_group,
    COUNT(*) AS assigned_customers,
    SUM(CASE WHEN post_all_deliv_orders = 0 THEN 1 ELSE 0 END) AS zero_deliv_overall,
    SUM(CASE WHEN post_night_deliv_orders = 0 THEN 1 ELSE 0 END) AS zero_deliv_night
FROM customer_panel
GROUP BY experiment_group
ORDER BY experiment_group;

-- 2. Customer-level means (Night, Day, Overall) including zero-order assigned customers
SELECT
    experiment_group,
    COUNT(*) AS n_cust,
    ROUND(AVG(post_night_conv_deliv), 4) AS night_conv,
    ROUND(AVG(post_night_deliv_orders), 4) AS night_orders_per_cust,
    ROUND(AVG(post_night_cm_pre), 4) AS night_cm_pre_per_cust,
    ROUND(AVG(post_night_cm_post_assigned), 4) AS night_cm_post_assigned_per_cust,
    ROUND(AVG(post_night_cm_post_ord_alloc), 4) AS night_cm_post_ord_alloc_per_cust,
    ROUND(AVG(post_day_deliv_orders), 4) AS day_orders_per_cust,
    ROUND(AVG(post_day_cm_pre), 4) AS day_cm_per_cust,
    ROUND(AVG(post_all_deliv_orders), 4) AS all_orders_per_cust,
    ROUND(AVG(post_all_cm_pre), 4) AS all_cm_pre_per_cust,
    ROUND(AVG(post_all_cm_post_assigned), 4) AS all_cm_post_assigned_per_cust
FROM customer_panel
GROUP BY experiment_group
ORDER BY experiment_group;

-- 3. Fixed night store cost allocated to each group (both methods)
SELECT
    experiment_group,
    ROUND(SUM(night_fixed_assigned_share), 2) AS fixed_cost_assigned_share,
    ROUND(SUM(post_night_night_cost_ord_alloc), 2) AS fixed_cost_order_alloc
FROM customer_panel
GROUP BY experiment_group
ORDER BY experiment_group;
