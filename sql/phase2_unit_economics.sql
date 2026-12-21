-- Phase 2: Unit economics queries (DuckDB SQL dialect)
-- Canonical GMV excludes CANCELLED orders:
--   Gross GMV = SUM(gmv) WHERE status = 'DELIVERED'
--   Net GMV   = SUM(gmv + refund_gmv) WHERE status = 'DELIVERED'
-- Primary rules:
--   Cancelled -> Rs 0 revenue, Rs 0 rider cost, Rs 0 packaging cost
--   Refunded  -> 22% * (GMV - discount - |refund|) + delivery_fee (rider + pkg still apply)
--   Night store cost -> Rs 2,300 * 16 night-enabled stores * 56 nights = Rs 2,060,800.00
--                       spread over DELIVERED night orders per store-night

-- 1. Hour band summary
SELECT
    hour_band,
    COUNT(*) AS placed_orders,
    SUM(CASE WHEN is_delivered THEN 1 ELSE 0 END) AS delivered_orders,
    ROUND(SUM(gross_gmv_canon), 2) AS gross_gmv,
    ROUND(SUM(net_gmv_canon), 2) AS net_gmv,
    ROUND(SUM(gross_gmv_canon) / NULLIF(SUM(CASE WHEN is_delivered THEN 1 ELSE 0 END), 0), 2) AS aov_gross,
    ROUND(SUM(net_revenue) / NULLIF(SUM(CASE WHEN is_delivered THEN 1 ELSE 0 END), 0), 2) AS net_rev_per_deliv,
    ROUND(SUM(rider_cost_applied) / NULLIF(SUM(CASE WHEN is_delivered THEN 1 ELSE 0 END), 0), 2) AS rider_per_deliv,
    ROUND(SUM(packaging_cost_applied) / NULLIF(SUM(CASE WHEN is_delivered THEN 1 ELSE 0 END), 0), 2) AS pkg_per_deliv,
    ROUND(SUM(cm_pre_night_cost) / NULLIF(SUM(CASE WHEN is_delivered THEN 1 ELSE 0 END), 0), 2) AS cm_pre_per_deliv,
    ROUND(SUM(night_store_cost_applied) / NULLIF(SUM(CASE WHEN is_delivered THEN 1 ELSE 0 END), 0), 2) AS night_cost_per_deliv,
    ROUND(SUM(cm_post_night_cost) / NULLIF(SUM(CASE WHEN is_delivered THEN 1 ELSE 0 END), 0), 2) AS cm_post_per_deliv,
    ROUND(SUM(cm_pre_night_cost), 2) AS cm_pre_total,
    ROUND(SUM(night_store_cost_applied), 2) AS night_store_cost,
    ROUND(SUM(cm_post_night_cost), 2) AS cm_post_total
FROM orders_econ
GROUP BY hour_band
ORDER BY
    CASE hour_band
        WHEN 'Night (00-04)' THEN 1
        WHEN 'Morning (06-11)' THEN 2
        WHEN 'Midday (11-17)' THEN 3
        WHEN 'Evening (17-22)' THEN 4
        WHEN 'Late Evening (22-00)' THEN 5
    END;

-- 2. City x Day/Night summary
SELECT
    city,
    day_or_night,
    SUM(CASE WHEN is_delivered THEN 1 ELSE 0 END) AS delivered_orders,
    ROUND(SUM(gross_gmv_canon), 2) AS gross_gmv,
    ROUND(SUM(net_gmv_canon), 2) AS net_gmv,
    ROUND(SUM(cm_pre_night_cost) / NULLIF(SUM(CASE WHEN is_delivered THEN 1 ELSE 0 END), 0), 2) AS cm_pre_per_deliv,
    ROUND(SUM(night_store_cost_applied) / NULLIF(SUM(CASE WHEN is_delivered THEN 1 ELSE 0 END), 0), 2) AS night_cost_per_deliv,
    ROUND(SUM(cm_post_night_cost) / NULLIF(SUM(CASE WHEN is_delivered THEN 1 ELSE 0 END), 0), 2) AS cm_post_per_deliv,
    ROUND(SUM(cm_pre_night_cost), 2) AS cm_pre_total,
    ROUND(SUM(night_store_cost_applied), 2) AS night_store_cost,
    ROUND(SUM(cm_post_night_cost), 2) AS cm_post_total
FROM orders_econ
GROUP BY city, day_or_night
ORDER BY city, day_or_night;

-- 3. Verify total store-night cost including zero-order nights
SELECT
    COUNT(*) AS total_store_nights,
    SUM(CASE WHEN sn_delivered_orders = 0 THEN 1 ELSE 0 END) AS zero_delivered_store_nights,
    ROUND(SUM(store_night_fixed_cost), 2) AS total_night_store_cost
FROM store_nights;
