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
