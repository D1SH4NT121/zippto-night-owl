"""Phase 2: Unit economics pipeline (revised per approved primary rules).

Canonical GMV definition (used across report & dashboard):
  - Excludes CANCELLED orders.
  - Gross GMV = sum(gmv) over DELIVERED orders.
  - Net GMV   = sum(gmv + refund_gmv) over DELIVERED orders (refund_gmv <= 0).

Primary accounting rules:
  - Cancelled orders: Rs 0 revenue, Rs 0 rider cost, Rs 0 packaging cost.
  - Refunded orders: net_revenue = 0.22 * (GMV - discount + refund_gmv) + delivery_fee.
    (Since refund_gmv is negative, this equals 0.22 * (GMV - discount - |refund|) + delivery_fee.)
    Rider and packaging costs still apply.
  - Night store cost: Rs 2,300 per night-enabled store per night since 2026-09-28
    (16 * 56 = 896 store-nights = Rs 2,060,800.00, including any 0-order nights in the total),
    spread evenly over that store-night's DELIVERED orders.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any
import numpy as np
import pandas as pd

SEED = 42
np.random.seed(SEED)

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
PROC_DIR = ROOT / "data" / "processed"
REPORT_DIR = ROOT / "report"

LAUNCH_DATE = pd.Timestamp("2026-09-28")

BAND_ORDER = [
    "Night (00-04)",
    "Morning (06-11)",
    "Midday (11-17)",
    "Evening (17-22)",
    "Late Evening (22-00)",
]


def assign_hour_band(hour: pd.Series) -> pd.Series:
    conds = [
        hour.isin([0, 1, 2, 3]),
        hour.isin([6, 7, 8, 9, 10]),
        hour.isin([11, 12, 13, 14, 15, 16]),
        hour.isin([17, 18, 19, 20, 21]),
        hour.isin([22, 23]),
    ]
    return pd.Series(np.select(conds, BAND_ORDER, default="Closed (04-06)"), index=hour.index)


def compute_scenario(
    df: pd.DataFrame,
    gross_margin_rate: float,
    packaging_cost: float,
    cancel_incurs_cost: bool,
    full_refund_lost: bool,
    prorata_disc_on_refund: bool = False,
    ignore_refunds: bool = False,
) -> pd.DataFrame:
    """Compute per-order revenue, cost, and contribution under a specified scenario."""
    is_deliv = df["is_delivered"].to_numpy()
    gmv = df["gmv"].to_numpy()
    disc = df["discount"].to_numpy()
    fee = df["delivery_fee"].to_numpy()
    ref_gmv = df["refund_gmv"].to_numpy()  # negative or 0
    ref_ratio = df["refund_ratio"].to_numpy()  # 0 to 1
    rider = df["rider_cost"].to_numpy()
    pkg = np.full(len(df), packaging_cost, dtype=float)
    night_alloc = df["night_store_cost_alloc"].to_numpy()

    base_goods_rev = gross_margin_rate * (gmv - disc)
    if ignore_refunds:
        ref_rev_adj = np.zeros(len(df))
    elif full_refund_lost:
        # Lose 100% of refund amount (instead of only the 22% margin on it)
        ref_rev_adj = ref_gmv
    elif prorata_disc_on_refund:
        ref_rev_adj = gross_margin_rate * (ref_gmv + ref_ratio * disc)
    else:
        # PRIMARY: 22% * (GMV - discount - |refund|) + fee == 22%*(GMV - discount) + fee + 22%*refund_gmv
        ref_rev_adj = gross_margin_rate * ref_gmv

    goods_rev = np.where(is_deliv, base_goods_rev, 0.0)
    fee_rev = np.where(is_deliv, fee, 0.0)
    ref_adj = np.where(is_deliv, ref_rev_adj, 0.0)
    net_rev = goods_rev + fee_rev + ref_adj

    if cancel_incurs_cost:
        rider_applied = rider.copy()
        pkg_applied = pkg.copy()
    else:
        rider_applied = np.where(is_deliv, rider, 0.0)
        pkg_applied = np.where(is_deliv, pkg, 0.0)

    cm_pre = net_rev - (rider_applied + pkg_applied)
    cm_post = cm_pre - night_alloc

    return pd.DataFrame(
        {
            "gross_gmv_canon": np.where(is_deliv, gmv, 0.0),
            "net_gmv_canon": np.where(is_deliv, gmv + ref_gmv, 0.0),
            "goods_margin_rev": goods_rev,
            "delivery_fee_rev": fee_rev,
            "refund_rev_adj": ref_adj,
            "net_revenue": net_rev,
            "rider_cost_applied": rider_applied,
            "packaging_cost_applied": pkg_applied,
            "variable_cost": rider_applied + pkg_applied,
            "cm_pre_night_cost": cm_pre,
            "night_store_cost_applied": night_alloc,
            "cm_post_night_cost": cm_post,
        },
        index=df.index,
    )


def summarize_table(df: pd.DataFrame, group_cols: list[str]) -> pd.DataFrame:
    """Aggregate unit economics using canonical delivered-order GMV & per-delivered-order ratios."""
    agg = (
        df.groupby(group_cols, observed=True)
        .agg(
            placed_orders=("order_id", "count"),
            delivered_orders=("is_delivered", "sum"),
            cancelled_orders=("is_cancelled", "sum"),
            refunded_orders=("has_refund", "sum"),
            gross_gmv=("gross_gmv_canon", "sum"),
            net_gmv=("net_gmv_canon", "sum"),
            discount_delivered=("discount", lambda s: s[df.loc[s.index, "is_delivered"]].sum()),
            refund_gmv=("refund_gmv", "sum"),
            delivery_fee_rev=("delivery_fee_rev", "sum"),
            net_revenue=("net_revenue", "sum"),
            rider_cost=("rider_cost_applied", "sum"),
            packaging_cost=("packaging_cost_applied", "sum"),
            cm_pre_total=("cm_pre_night_cost", "sum"),
            night_store_cost=("night_store_cost_applied", "sum"),
            cm_post_total=("cm_post_night_cost", "sum"),
        )
        .reset_index()
    )
    d = agg["delivered_orders"].replace(0, np.nan)
    agg["aov_gross"] = (agg["gross_gmv"] / d).round(2)
    agg["aov_net"] = (agg["net_gmv"] / d).round(2)
    agg["avg_fee"] = (agg["delivery_fee_rev"] / d).round(2)
    agg["net_rev_per_deliv"] = (agg["net_revenue"] / d).round(2)
    agg["rider_per_deliv"] = (agg["rider_cost"] / d).round(2)
    agg["pkg_per_deliv"] = (agg["packaging_cost"] / d).round(2)
    agg["cm_pre_per_deliv"] = (agg["cm_pre_total"] / d).round(2)
    agg["night_cost_per_deliv"] = (agg["night_store_cost"] / d).round(2)
    agg["cm_post_per_deliv"] = (agg["cm_post_total"] / d).round(2)
    for col in [
        "gross_gmv", "net_gmv", "discount_delivered", "refund_gmv",
        "delivery_fee_rev", "net_revenue", "rider_cost", "packaging_cost",
        "cm_pre_total", "night_store_cost", "cm_post_total",
    ]:
        agg[col] = agg[col].round(2)
    return agg


def run_phase2() -> None:
    PROC_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    cost_sheet = json.loads((RAW_DIR / "cost_sheet.json").read_text(encoding="utf-8"))
    gross_margin_rate = float(cost_sheet["gross_margin_on_goods"])
    packaging_cost = float(cost_sheet["packaging_cost_per_order"])
    store_night_cost = float(cost_sheet["night_store_cost_per_store_per_night_inr"])

    orders = pd.read_parquet(PROC_DIR / "orders_clean.parquet")
    stores = pd.read_parquet(PROC_DIR / "stores_clean.parquet")
    cost_hour = pd.read_parquet(PROC_DIR / "cost_rider_by_hour.parquet")

    orders = orders.merge(
        cost_hour.rename(columns={"hour": "order_hour_ist", "rider_cost_per_order": "rider_cost"}),
        on="order_hour_ist",
        how="left",
        validate="many_to_one",
    )
    assert orders["rider_cost"].notna().all(), "Missing rider cost for some IST hours!"

    orders["hour_band"] = pd.Categorical(
        assign_hour_band(orders["order_hour_ist"]), categories=BAND_ORDER, ordered=True
    )
    orders["day_or_night"] = np.where(orders["is_night"], "Night (00-04)", "Day (06-00)")

    # Night store fixed cost grid: include EVERY night-enabled store-night since launch (even 0-order nights)
    ne_stores = sorted(stores.loc[stores["night_enabled"], "store_id"].tolist())
    post_dates = pd.date_range(LAUNCH_DATE, orders["order_date_ist"].max())
    full_grid = pd.MultiIndex.from_product(
        [post_dates, ne_stores], names=["order_date_ist", "store_id"]
    ).to_frame(index=False)
    sn_counts = (
        orders.loc[orders["is_night"] & orders["is_post_launch"]]
        .groupby(["order_date_ist", "store_id"])
        .agg(sn_placed_orders=("order_id", "count"), sn_delivered_orders=("is_delivered", "sum"))
        .reset_index()
    )
    sn_grid = full_grid.merge(sn_counts, on=["order_date_ist", "store_id"], how="left")
    sn_grid["sn_placed_orders"] = sn_grid["sn_placed_orders"].fillna(0).astype(int)
    sn_grid["sn_delivered_orders"] = sn_grid["sn_delivered_orders"].fillna(0).astype(int)
    sn_grid["store_night_fixed_cost"] = store_night_cost

    zero_placed_nights = int((sn_grid["sn_placed_orders"] == 0).sum())
    zero_deliv_nights = int((sn_grid["sn_delivered_orders"] == 0).sum())
    total_store_nights = len(sn_grid)
    total_night_store_cost = float(sn_grid["store_night_fixed_cost"].sum())
    unallocated_zero_night_cost = float(
        sn_grid.loc[sn_grid["sn_delivered_orders"] == 0, "store_night_fixed_cost"].sum()
    )

    orders = orders.merge(
        sn_grid[["order_date_ist", "store_id", "sn_placed_orders", "sn_delivered_orders", "store_night_fixed_cost"]],
        on=["order_date_ist", "store_id"],
        how="left",
    )
    orders["store_night_fixed_cost"] = orders["store_night_fixed_cost"].where(
        orders["is_night"] & orders["is_post_launch"], 0.0
    )
    # PRIMARY: spread each store-night's Rs 2,300 over its DELIVERED night orders
    orders["night_store_cost_alloc"] = np.where(
        orders["is_night"] & orders["is_post_launch"] & orders["is_delivered"] & (orders["sn_delivered_orders"] > 0),
        orders["store_night_fixed_cost"] / orders["sn_delivered_orders"].replace(0, 1),
        0.0,
    )
    assert round(float(orders["night_store_cost_alloc"].sum()) + unallocated_zero_night_cost, 2) == round(
        total_night_store_cost, 2
    )

    # Save store-night grid for DuckDB SQL queries & dashboard
    sn_grid.to_parquet(PROC_DIR / "store_nights.parquet", index=False)

    # Compute PRIMARY scenario
    prim = compute_scenario(
        orders, gross_margin_rate, packaging_cost,
        cancel_incurs_cost=False,
        full_refund_lost=False,
    )
    orders = pd.concat([orders, prim], axis=1)
    orders.to_parquet(PROC_DIR / "orders_with_economics.parquet", index=False)

    # Summary tables
    by_band = summarize_table(orders, ["hour_band"])
    by_dn = summarize_table(orders, ["day_or_night"])
    by_city = summarize_table(orders, ["city"])
    by_city_dn = summarize_table(orders, ["city", "day_or_night"])
    by_city_band = summarize_table(orders, ["city", "hour_band"])
    by_night_group = summarize_table(orders[orders["is_night"]], ["experiment_group"])
    by_night_city_group = summarize_table(orders[orders["is_night"]], ["city", "experiment_group"])
    by_post_dn = summarize_table(orders, ["period", "day_or_night"])

    by_band.to_csv(PROC_DIR / "phase2_by_hour_band.csv", index=False)
    by_dn.to_csv(PROC_DIR / "phase2_by_day_night.csv", index=False)
    by_city.to_csv(PROC_DIR / "phase2_by_city.csv", index=False)
    by_city_dn.to_csv(PROC_DIR / "phase2_by_city_day_night.csv", index=False)
    by_city_band.to_csv(PROC_DIR / "phase2_by_city_hour_band.csv", index=False)
    by_night_group.to_csv(PROC_DIR / "phase2_by_night_group.csv", index=False)
    by_night_city_group.to_csv(PROC_DIR / "phase2_by_city_night_group.csv", index=False)
    by_post_dn.to_csv(PROC_DIR / "phase2_by_period_day_night.csv", index=False)

    # Sensitivity scenarios requested + reference comparisons
    scenarios = [
        ("Primary: cancelled=0 cost, refund=22% margin loss", False, False, False, False, True),
        ("Sens 1: cancelled incurs rider + packaging", True, False, False, False, False),
        ("Sens 2: full refund amount lost (100% of refund)", False, True, False, False, False),
        ("Sens 1+2: cancelled incurs cost + full refund lost", True, True, False, False, False),
        ("Ref: refund 22% with pro-rata discount", False, False, True, False, False),
        ("Ref: ignore refunds completely", False, False, False, True, False),
    ]
    night_mask = orders["is_night"].to_numpy()
    day_mask = ~night_mask
    n_night_deliv = int(orders.loc[night_mask, "is_delivered"].sum())
    n_day_deliv = int(orders.loc[day_mask, "is_delivered"].sum())
    ctrl_night_mask = night_mask & orders["experiment_group"].eq("control").to_numpy()
    trt_night_mask = night_mask & orders["experiment_group"].eq("free_delivery").to_numpy()
    n_ctrl_deliv = int(orders.loc[ctrl_night_mask, "is_delivered"].sum())
    n_trt_deliv = int(orders.loc[trt_night_mask, "is_delivered"].sum())

    sens_rows = []
    for label, cic, frl, prd, ign, is_prim in scenarios:
        sc = compute_scenario(orders, gross_margin_rate, packaging_cost, cic, frl, prd, ign)
        n_cm_pre = float(sc.loc[night_mask, "cm_pre_night_cost"].sum())
        n_cm_post = float(sc.loc[night_mask, "cm_post_night_cost"].sum())
        d_cm_post = float(sc.loc[day_mask, "cm_post_night_cost"].sum())
        ctrl_pre_d = float(sc.loc[ctrl_night_mask, "cm_pre_night_cost"].sum()) / n_ctrl_deliv
        ctrl_post_d = float(sc.loc[ctrl_night_mask, "cm_post_night_cost"].sum()) / n_ctrl_deliv
        trt_pre_d = float(sc.loc[trt_night_mask, "cm_pre_night_cost"].sum()) / n_trt_deliv
        trt_post_d = float(sc.loc[trt_night_mask, "cm_post_night_cost"].sum()) / n_trt_deliv
        sens_rows.append(
            {
                "scenario": label,
                "is_primary": is_prim,
                "night_cm_pre_per_deliv": round(n_cm_pre / n_night_deliv, 2),
                "night_cm_post_per_deliv": round(n_cm_post / n_night_deliv, 2),
                "night_cm_post_total_inr": round(n_cm_post, 2),
                "ctrl_night_post_per_deliv": round(ctrl_post_d, 2),
                "trt_night_post_per_deliv": round(trt_post_d, 2),
                "ctrl_night_pre_per_deliv": round(ctrl_pre_d, 2),
                "trt_night_pre_per_deliv": round(trt_pre_d, 2),
                "day_cm_per_deliv": round(d_cm_post / n_day_deliv, 2),
                "day_cm_total_inr": round(d_cm_post, 2),
                "overall_cm_post_total_inr": round(float(sc["cm_post_night_cost"].sum()), 2),
            }
        )
    sens_df = pd.DataFrame(sens_rows)
    sens_df.to_csv(PROC_DIR / "phase2_sensitivity.csv", index=False)

    # Break-even analysis (in DELIVERED night orders per store per night — matches primary denominator!)
    night_deliv = orders[orders["is_night"] & orders["is_delivered"]].copy()
    night_cm_pre_ex_fee_per_deliv = float((night_deliv["cm_pre_night_cost"] - night_deliv["delivery_fee_rev"]).mean())
    avg_deliv_per_sn = float(len(night_deliv) / total_store_nights)
    avg_placed_per_sn = float(orders["is_night"].sum() / total_store_nights)
    deliv_rate_night = float(len(night_deliv) / orders["is_night"].sum())

    fee_scenarios = [
        ("Free delivery (Rs 0)", 0.0),
        (f"Blended actual (Rs {float(night_deliv['delivery_fee_rev'].mean()):.2f})", float(night_deliv["delivery_fee_rev"].mean())),
        ("Day-level fee (Rs 15)", 15.0),
        ("Control night fee (Rs 25)", 25.0),
        ("Fee Rs 30", 30.0),
        ("Fee Rs 35", 35.0),
        ("Fee Rs 40", 40.0),
        ("Fee Rs 50", 50.0),
    ]
    be_rows = []
    for label, fee_val in fee_scenarios:
        cm_pre_at_fee = night_cm_pre_ex_fee_per_deliv + fee_val
        be_deliv = store_night_cost / cm_pre_at_fee if cm_pre_at_fee > 0 else None
        be_placed = be_deliv / deliv_rate_night if be_deliv is not None else None
        be_rows.append(
            {
                "scenario": label,
                "fee_inr": round(fee_val, 2),
                "cm_pre_per_deliv_inr": round(cm_pre_at_fee, 2),
                "breakeven_deliv_per_store_night": round(be_deliv, 1) if be_deliv is not None else None,
                "actual_avg_deliv_per_store_night": round(avg_deliv_per_sn, 2),
                "gap_deliv_orders": round(be_deliv - avg_deliv_per_sn, 1) if be_deliv is not None else None,
                "breakeven_placed_equiv": round(be_placed, 1) if be_placed is not None else None,
                "profit_per_store_night_at_actual_vol_inr": round(cm_pre_at_fee * avg_deliv_per_sn - store_night_cost, 2),
            }
        )
    be_df = pd.DataFrame(be_rows)
    be_df.to_csv(PROC_DIR / "phase2_breakeven.csv", index=False)

    # City-level night break-even (OLD naive actual-vol retained ONLY as reference; replaced by CONTROL-SCALED!)
    exp_df = pd.read_parquet(PROC_DIR / "experiment_clean.parquet")
    cust_df = pd.read_parquet(PROC_DIR / "customers_clean.parquet")
    cust_city = exp_df.merge(cust_df[["customer_id", "city"]], on="customer_id", how="left", validate="one_to_one")
    city_cust_counts = cust_city.groupby(["city", "experiment_group"]).size().unstack(fill_value=0)

    # Control-only counterfactual scaling to ALL assigned customers in each city:
    #   All 8 post-launch weeks (W9-W16, 56 nights) AND steady-state Weeks 5-8 (W13-W16, 28 nights)
    ctrl_be_rows = []
    windows = [
        ("All 8 wks (W1-W8 post)", pd.Timestamp("2026-09-28"), pd.Timestamp("2026-11-22")),
        ("Steady state (W5-W8 post)", pd.Timestamp("2026-10-26"), pd.Timestamp("2026-11-22")),
    ]
    for win_label, d_start, d_end in windows:
        n_nights_w = int((d_end - d_start).days + 1)
        nw = night_deliv[(night_deliv["order_date_ist"] >= d_start) & (night_deliv["order_date_ist"] <= d_end)]
        nw_ctrl = nw[nw["experiment_group"] == "control"]
        for city in sorted(orders["city"].unique()):
            n_ctrl_c = int(city_cust_counts.loc[city, "control"])
            n_tot_c = int(city_cust_counts.loc[city].sum())
            n_stores_c = int(stores.loc[(stores["city"] == city) & (stores["night_enabled"]), "store_id"].nunique())
            sn_c = n_stores_c * n_nights_w
            ctrl_deliv_c = int((nw_ctrl["city"] == city).sum())
            ctrl_cm_pre_c = float(nw_ctrl.loc[nw_ctrl["city"] == city, "cm_pre_night_cost"].sum())
            ctrl_ord_per_cust = ctrl_deliv_c / n_ctrl_c
            scaled_deliv_c = ctrl_ord_per_cust * n_tot_c
            scaled_deliv_per_sn = scaled_deliv_c / sn_c
            cm_pre_per_deliv_c = ctrl_cm_pre_c / ctrl_deliv_c
            be_deliv_per_sn_c = store_night_cost / cm_pre_per_deliv_c
            fixed_cost_c = sn_c * store_night_cost
            cm_post_total_c = scaled_deliv_c * cm_pre_per_deliv_c - fixed_cost_c
            ctrl_be_rows.append(
                {
                    "window": win_label,
                    "city": city,
                    "nights": n_nights_w,
                    "store_nights": sn_c,
                    "ctrl_customers": n_ctrl_c,
                    "total_customers": n_tot_c,
                    "ctrl_night_deliv_orders": ctrl_deliv_c,
                    "ctrl_deliv_per_cust": round(ctrl_ord_per_cust, 4),
                    "scaled_night_deliv_orders": round(scaled_deliv_c, 1),
                    "scaled_deliv_per_store_night": round(scaled_deliv_per_sn, 2),
                    "ctrl_cm_pre_per_deliv_inr": round(cm_pre_per_deliv_c, 2),
                    "breakeven_deliv_per_store_night": round(be_deliv_per_sn_c, 1),
                    "gap_vs_breakeven_per_sn": round(scaled_deliv_per_sn - be_deliv_per_sn_c, 2),
                    "fixed_cost_inr": round(fixed_cost_c, 2),
                    "projected_cm_post_total_inr": round(cm_post_total_c, 2),
                    "breaks_even_at_rs25": bool(cm_post_total_c >= 0),
                }
            )
        # Also add All-4-Cities Total row for this window
        sub_tot = [r for r in ctrl_be_rows if r["window"] == win_label]
        tot_sn = sum(r["store_nights"] for r in sub_tot)
        tot_ctrl_c = sum(r["ctrl_customers"] for r in sub_tot)
        tot_all_c = sum(r["total_customers"] for r in sub_tot)
        tot_ctrl_ord = sum(r["ctrl_night_deliv_orders"] for r in sub_tot)
        tot_scaled_ord = sum(r["scaled_night_deliv_orders"] for r in sub_tot)
        tot_fixed = sum(r["fixed_cost_inr"] for r in sub_tot)
        tot_cm_pre_val = float(nw_ctrl["cm_pre_night_cost"].sum())
        tot_cm_pre_per_d = tot_cm_pre_val / tot_ctrl_ord
        tot_be_sn = store_night_cost / tot_cm_pre_per_d
        tot_scaled_sn = tot_scaled_ord / tot_sn
        tot_cm_post = sum(r["projected_cm_post_total_inr"] for r in sub_tot)
        ctrl_be_rows.append(
            {
                "window": win_label,
                "city": "ALL 4 CITIES",
                "nights": n_nights_w,
                "store_nights": tot_sn,
                "ctrl_customers": tot_ctrl_c,
                "total_customers": tot_all_c,
                "ctrl_night_deliv_orders": tot_ctrl_ord,
                "ctrl_deliv_per_cust": round(tot_ctrl_ord / tot_ctrl_c, 4),
                "scaled_night_deliv_orders": round(tot_scaled_ord, 1),
                "scaled_deliv_per_store_night": round(tot_scaled_sn, 2),
                "ctrl_cm_pre_per_deliv_inr": round(tot_cm_pre_per_d, 2),
                "breakeven_deliv_per_store_night": round(tot_be_sn, 1),
                "gap_vs_breakeven_per_sn": round(tot_scaled_sn - tot_be_sn, 2),
                "fixed_cost_inr": round(tot_fixed, 2),
                "projected_cm_post_total_inr": round(tot_cm_post, 2),
                "breaks_even_at_rs25": bool(tot_cm_post >= 0),
            }
        )
    ctrl_be_df = pd.DataFrame(ctrl_be_rows)
    ctrl_be_df.to_csv(PROC_DIR / "phase2_city_breakeven_control_scaled.csv", index=False)

    # Keep legacy file labeled as naive (actual volume, do not use for Rs 25 city claim)
    city_sn_rows = []
    for city in sorted(orders["city"].unique()):
        nc = night_deliv[night_deliv["city"] == city]
        n_stores_c = int(stores.loc[(stores["city"] == city) & (stores["night_enabled"]), "store_id"].nunique())
        sn_c = n_stores_c * len(post_dates)
        avg_deliv_c = len(nc) / sn_c
        cm_pre_ex_fee_c = float((nc["cm_pre_night_cost"] - nc["delivery_fee_rev"]).mean())
        for grp, fee_c in [
            ("Actual blended", float(nc["delivery_fee_rev"].mean())),
            ("Free (Rs 0)", 0.0),
        ]:
            cm_c = cm_pre_ex_fee_c + fee_c
            be_c = store_night_cost / cm_c if cm_c > 0 else None
            city_sn_rows.append(
                {
                    "city": city,
                    "fee_scenario": grp,
                    "store_nights": sn_c,
                    "avg_deliv_per_store_night": round(avg_deliv_c, 2),
                    "cm_pre_per_deliv_inr": round(cm_c, 2),
                    "breakeven_deliv_per_store_night": round(be_c, 1) if be_c is not None else None,
                    "cm_post_total_at_actual_vol_inr": round(cm_c * len(nc) - sn_c * store_night_cost, 2),
                }
            )
    city_be_df = pd.DataFrame(city_sn_rows)
    city_be_df.to_csv(PROC_DIR / "phase2_city_breakeven.csv", index=False)

    required_cm_pre_deliv = store_night_cost / avg_deliv_per_sn
    breakeven_fee_at_actual_vol = required_cm_pre_deliv - night_cm_pre_ex_fee_per_deliv

    # Canonical GMV totals (excluding CANCELLED!)
    deliv_all = orders[orders["is_delivered"]]
    gmv_gross_total = float(deliv_all["gmv"].sum())
    gmv_refund_total = float(deliv_all["refund_gmv"].sum())
    gmv_net_total = float(deliv_all["net_gmv"].sum())
    cancelled_value_memo = float(orders.loc[orders["is_cancelled"], "gmv"].sum())

    # Does the night conclusion change in ANY scenario?
    night_all_neg_post = bool((sens_df["night_cm_post_total_inr"] < 0).all())
    night_all_pos_pre = bool((sens_df["night_cm_pre_per_deliv"] > 0).all())

    summary: dict[str, Any] = {
        "seed": SEED,
        "cost_sheet": cost_sheet,
        "gmv_definition": "Excludes CANCELLED orders. Gross GMV = delivered orders' gmv. Net GMV = Gross GMV + refund_gmv (net of refunds).",
        "gmv_totals_canonical": {
            "delivered_orders": int(len(deliv_all)),
            "cancelled_orders": int(orders["is_cancelled"].sum()),
            "placed_orders": int(len(orders)),
            "gross_gmv_inr": round(gmv_gross_total, 2),
            "refund_gmv_inr": round(gmv_refund_total, 2),
            "net_gmv_inr": round(gmv_net_total, 2),
            "cancelled_order_value_excluded_inr": round(cancelled_value_memo, 2),
        },
        "primary_rule": {
            "cancelled": "No revenue, no rider cost, no packaging cost.",
            "refunded": "net_revenue = 22% * (GMV - discount - |refund|) + delivery_fee; rider and packaging still apply.",
            "night_store_cost": "Rs 2,300 per night-enabled store-night since 2026-09-28 (incl. 0-order nights in total), spread over delivered night orders.",
            "hour_bands": BAND_ORDER,
        },
        "store_nights": {
            "night_enabled_stores": len(ne_stores),
            "post_launch_nights": len(post_dates),
            "total_store_nights": total_store_nights,
            "zero_placed_store_nights": zero_placed_nights,
            "zero_delivered_store_nights": zero_deliv_nights,
            "total_night_store_cost_inr": round(total_night_store_cost, 2),
            "unallocated_zero_night_cost_inr": round(unallocated_zero_night_cost, 2),
            "avg_placed_per_store_night": round(avg_placed_per_sn, 2),
            "avg_deliv_per_store_night": round(avg_deliv_per_sn, 2),
            "night_delivery_rate": round(deliv_rate_night, 4),
        },
        "headline_totals": {
            "overall_net_revenue_inr": round(float(orders["net_revenue"].sum()), 2),
            "overall_cm_pre_inr": round(float(orders["cm_pre_night_cost"].sum()), 2),
            "overall_cm_post_inr": round(float(orders["cm_post_night_cost"].sum()), 2),
            "day_delivered_orders": int(n_day_deliv),
            "day_cm_per_deliv_inr": round(float(orders.loc[day_mask, "cm_post_night_cost"].sum() / n_day_deliv), 2),
            "day_cm_total_inr": round(float(orders.loc[day_mask, "cm_post_night_cost"].sum()), 2),
            "night_delivered_orders": int(n_night_deliv),
            "night_cm_pre_per_deliv_inr": round(float(orders.loc[night_mask, "cm_pre_night_cost"].sum() / n_night_deliv), 2),
            "night_cm_pre_total_inr": round(float(orders.loc[night_mask, "cm_pre_night_cost"].sum()), 2),
            "night_cost_per_deliv_inr": round(float(orders.loc[night_mask, "night_store_cost_applied"].sum() / n_night_deliv), 2),
            "night_cm_post_per_deliv_inr": round(float(orders.loc[night_mask, "cm_post_night_cost"].sum() / n_night_deliv), 2),
            "night_cm_post_total_inr": round(float(orders.loc[night_mask, "cm_post_night_cost"].sum()), 2),
            "night_cm_pre_ex_fee_per_deliv_inr": round(night_cm_pre_ex_fee_per_deliv, 2),
            "required_cm_pre_per_deliv_at_actual_vol_inr": round(required_cm_pre_deliv, 2),
            "breakeven_fee_at_actual_vol_inr": round(breakeven_fee_at_actual_vol, 2),
        },
        "robustness": {
            "night_always_negative_post_fixed_cost": night_all_neg_post,
            "night_always_positive_pre_fixed_cost": night_all_pos_pre,
        },
    }
    (PROC_DIR / "phase2_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    # Build Markdown report
    def df_to_md(d: pd.DataFrame) -> str:
        cols = list(d.columns)
        lines = ["| " + " | ".join(cols) + " |", "|" + "|".join(["---"] * len(cols)) + "|"]
        for _, r in d.iterrows():
            vals = []
            for c in cols:
                v = r[c]
                if isinstance(v, (float, np.floating)):
                    vals.append("—" if pd.isna(v) else f"{v:,.2f}")
                elif isinstance(v, (int, np.integer)):
                    vals.append(f"{int(v):,}")
                else:
                    vals.append(str(v))
            lines.append("| " + " | ".join(vals) + " |")
        return "\n".join(lines)

    md = [
        "# Phase 2: Unit Economics Summary (Revised Primary Rules)",
        "",
        "## Canonical Definitions",
        "- **GMV (excludes CANCELLED orders)**:",
        f"  - Gross GMV (delivered): **₹{gmv_gross_total:,.2f}** across **{len(deliv_all):,}** delivered orders",
        f"  - Refunds: **₹{gmv_refund_total:,.2f}** across **{int(deliv_all['has_refund'].sum()):,}** refunded orders",
        f"  - Net GMV (delivered, net of refunds): **₹{gmv_net_total:,.2f}**",
        f"  - *(Memo: excluded cancelled order value = ₹{cancelled_value_memo:,.2f} across {int(orders['is_cancelled'].sum()):,} cancelled orders)*",
        "- **Primary accounting rules**:",
        "  - Cancelled: `₹0` revenue, `₹0` rider cost, `₹0` packaging cost.",
        "  - Refunded: `net_revenue = 22% × (GMV − discount − |refund|) + delivery fee`; rider and packaging still apply.",
        f"  - Night store cost: `₹{store_night_cost:,.0f}` × `{len(ne_stores)}` stores × `{len(post_dates)}` nights = **`₹{total_night_store_cost:,.2f}`** (`{zero_placed_nights}` zero-order nights, `{zero_deliv_nights}` zero-delivered nights), spread over **delivered** night orders of each store-night.",
        f"- **Hour bands**: {', '.join(BAND_ORDER)} (hours 04–06 IST closed, 0 orders).",
        "",
        "## Day vs Night Overview (Per Delivered Order & Total ₹)",
        df_to_md(by_dn[["day_or_night", "placed_orders", "delivered_orders", "gross_gmv", "net_gmv", "aov_gross", "net_rev_per_deliv", "rider_per_deliv", "pkg_per_deliv", "cm_pre_per_deliv", "night_cost_per_deliv", "cm_post_per_deliv", "cm_pre_total", "night_store_cost", "cm_post_total"]]),
        "",
        "## By Hour Band",
        df_to_md(by_band[["hour_band", "delivered_orders", "aov_gross", "net_rev_per_deliv", "rider_per_deliv", "pkg_per_deliv", "cm_pre_per_deliv", "night_cost_per_deliv", "cm_post_per_deliv", "cm_pre_total", "night_store_cost", "cm_post_total"]]),
        "",
        "## By City (All Hours)",
        df_to_md(by_city[["city", "delivered_orders", "gross_gmv", "net_gmv", "cm_pre_per_deliv", "night_cost_per_deliv", "cm_post_per_deliv", "cm_pre_total", "night_store_cost", "cm_post_total"]]),
        "",
        "## By City × Day/Night",
        df_to_md(by_city_dn[["city", "day_or_night", "delivered_orders", "aov_gross", "cm_pre_per_deliv", "night_cost_per_deliv", "cm_post_per_deliv", "cm_pre_total", "night_store_cost", "cm_post_total"]]),
        "",
        "## Full Hour Band × City Margin Table",
        df_to_md(by_city_band[["city", "hour_band", "placed_orders", "delivered_orders", "gross_gmv", "net_gmv", "aov_gross", "net_rev_per_deliv", "rider_per_deliv", "pkg_per_deliv", "cm_pre_per_deliv", "night_cost_per_deliv", "cm_post_per_deliv", "cm_pre_total", "night_store_cost", "cm_post_total"]]),
        "",
        "## Night Orders by Experiment Group (Post-Launch)",
        df_to_md(by_night_group[["experiment_group", "delivered_orders", "aov_gross", "avg_fee", "net_rev_per_deliv", "cm_pre_per_deliv", "night_cost_per_deliv", "cm_post_per_deliv", "cm_pre_total", "night_store_cost", "cm_post_total"]]),
        "",
        "## Sensitivity Analysis",
        df_to_md(sens_df[["scenario", "night_cm_pre_per_deliv", "night_cm_post_per_deliv", "night_cm_post_total_inr", "ctrl_night_post_per_deliv", "trt_night_post_per_deliv", "day_cm_per_deliv", "overall_cm_post_total_inr"]]),
        "",
        f"**Does the night conclusion change in any scenario?** All scenarios negative post fixed cost: `{night_all_neg_post}`; all positive pre fixed cost: `{night_all_pos_pre}`.",
        "",
        "## Night Break-Even Analysis (Delivered Orders per Store-Night)",
        f"- Actual average delivered night orders/store-night: **{avg_deliv_per_sn:.2f}** (placed: {avg_placed_per_sn:.2f}; delivery rate: {deliv_rate_night:.2%})",
        f"- Night CM pre fixed cost, **excluding delivery fee**: **₹{night_cm_pre_ex_fee_per_deliv:.2f}/delivered order**",
        f"- Required CM pre fixed cost at actual volume: **₹{required_cm_pre_deliv:.2f}/delivered order**",
        f"- Break-even delivery fee at actual volume: **₹{breakeven_fee_at_actual_vol:.2f}**",
        "",
        df_to_md(be_df),
        "",
        "## City-Level Night Break-Even at ₹25 Fee (Control-Scaled Counterfactual)",
        "",
        "> **Correction**: Earlier draft multiplied *actual blended* volume (which includes ~50% `free_delivery` orders boosted by the ₹0 waiver) by ₹25 margin, overstating profit at ₹25. Below scales **control-group-only** night delivered orders per assigned customer to all assigned customers in each city.",
        "",
        "**Assumptions:**",
        "- Randomisation holds within each city, so `free_delivery` customers would order at the `control` rate if charged ₹25.",
        "- No store capacity or rider-supply shift when moving everyone to ₹25 (if anything, lower volume slightly improves delivery speed).",
        "- Weeks 5–8 (`2026-10-26` to `2026-11-22`, 28 nights) represent steady-state demand after the Weeks 1–4 novelty surge faded.",
        "- Festive seasonality (Oct–Nov) and future promo changes are not adjusted out.",
        "",
        df_to_md(ctrl_be_df[["window", "city", "store_nights", "ctrl_deliv_per_cust", "scaled_deliv_per_store_night", "ctrl_cm_pre_per_deliv_inr", "breakeven_deliv_per_store_night", "gap_vs_breakeven_per_sn", "projected_cm_post_total_inr", "breaks_even_at_rs25"]]),
        "",
        "## City-Level Night Actual Blended vs Free-Delivery (Reference Only, Not ₹25 Counterfactual)",
        df_to_md(city_be_df),
    ]
    (REPORT_DIR / "phase2_unit_economics.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    run_phase2()
