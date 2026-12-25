"""Phase 5: Build compact processed files in data/app/ for fast Streamlit Community Cloud loading.

All files written to data/app/ are small and safe to commit to git (data/raw and data/processed stay gitignored).
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROC_DIR = ROOT / "data" / "processed"
APP_DIR = ROOT / "data" / "app"


def build_app_data() -> None:
    APP_DIR.mkdir(parents=True, exist_ok=True)
    orders = pd.read_parquet(PROC_DIR / "orders_with_economics.parquet")

    # Ensure clean string/int types for lightweight Parquet compression
    orders["week_start_str"] = orders["week_start_ist"].dt.strftime("%Y-%m-%d")
    orders["period_label"] = np.where(
        orders["period"] == "pre_launch",
        "Pre-Experiment (W1-W8)",
        "Post-Launch Experiment (W9-W16)",
    )
    orders["hour_band_str"] = orders["hour_band"].astype(str)
    orders["on_time_int"] = orders["is_on_time"].fillna(0).astype(int)

    # 1. Main additive cube: week x city x store x hour_band x hour x experiment_group
    cube_cols = [
        "week_num",
        "week_start_str",
        "period_label",
        "city",
        "store_id",
        "night_enabled",
        "hour_band_str",
        "order_hour_ist",
        "experiment_group",
    ]
    cube = (
        orders.groupby(cube_cols, observed=True)
        .agg(
            placed_orders=("order_id", "count"),
            delivered_orders=("is_delivered", "sum"),
            cancelled_orders=("is_cancelled", "sum"),
            refunded_orders=("has_refund", "sum"),
            on_time_orders=("on_time_int", "sum"),
            gross_gmv=("gross_gmv_canon", "sum"),
            net_gmv=("net_gmv_canon", "sum"),
            net_revenue=("net_revenue", "sum"),
            delivery_fee_rev=("delivery_fee_rev", "sum"),
            rider_cost=("rider_cost_applied", "sum"),
            packaging_cost=("packaging_cost_applied", "sum"),
            cm_pre_total=("cm_pre_night_cost", "sum"),
            night_store_cost=("night_store_cost_applied", "sum"),
            cm_post_total=("cm_post_night_cost", "sum"),
        )
        .reset_index()
        .rename(columns={"week_start_str": "week_start", "hour_band_str": "hour_band"})
    )
    # Compact numeric dtypes
    for c in ["week_num", "order_hour_ist", "placed_orders", "delivered_orders", "cancelled_orders", "refunded_orders", "on_time_orders"]:
        cube[c] = cube[c].astype(np.int32)
    cube.to_parquet(APP_DIR / "cube_orders.parquet", index=False, compression="zstd")

    # 2. Compact customer-slice table for EXACT repeat rate under any combination of filters
    #    (city, hour_band, week_num, experiment_group, customer_id) -> delivered_orders
    deliv = orders[orders["is_delivered"]].copy()
    deliv["cust_int"] = deliv["customer_id"].str.slice(1).astype(np.int32)
    cust_slice = (
        deliv.groupby(["city", "hour_band_str", "week_num", "experiment_group", "cust_int"], observed=True)
        .size()
        .reset_index(name="deliv_n")
        .rename(columns={"hour_band_str": "hour_band"})
    )
    cust_slice["week_num"] = cust_slice["week_num"].astype(np.int8)
    cust_slice["deliv_n"] = cust_slice["deliv_n"].astype(np.int16)
    cust_slice["city"] = cust_slice["city"].astype("category")
    cust_slice["hour_band"] = cust_slice["hour_band"].astype("category")
    cust_slice["experiment_group"] = cust_slice["experiment_group"].astype("category")
    cust_slice.to_parquet(APP_DIR / "cust_repeat_cube.parquet", index=False, compression="zstd")

    # 2b. Exact night margin waterfall per delivered night order (since launch, no calc change)
    night_d = orders[orders["is_night"] & orders["is_delivered"]]
    nd = len(night_d)
    w_goods = float((night_d["goods_margin_rev"] + night_d["refund_rev_adj"]).sum()) / nd
    w_fee = float(night_d["delivery_fee_rev"].sum()) / nd
    w_rider = -float(night_d["rider_cost_applied"].sum()) / nd
    w_pkg = -float(night_d["packaging_cost_applied"].sum()) / nd
    w_pre = float(night_d["cm_pre_night_cost"].sum()) / nd
    w_store = -float(night_d["night_store_cost_applied"].sum()) / nd
    w_post = float(night_d["cm_post_night_cost"].sum()) / nd
    pd.DataFrame([
        {"step": "Goods margin", "value": round(w_goods, 2), "kind": "plus", "total": round(w_goods, 2)},
        {"step": "Delivery fee", "value": round(w_fee, 2), "kind": "plus", "total": round(w_goods + w_fee, 2)},
        {"step": "Rider", "value": round(w_rider, 2), "kind": "minus", "total": round(w_goods + w_fee + w_rider, 2)},
        {"step": "Packaging", "value": round(w_pkg, 2), "kind": "minus", "total": round(w_pre, 2)},
        {"step": "Before store cost", "value": round(w_pre, 2), "kind": "subtotal", "total": round(w_pre, 2)},
        {"step": "Store cost", "value": round(w_store, 2), "kind": "minus", "total": round(w_post, 2)},
        {"step": "Final margin", "value": round(w_post, 2), "kind": "final", "total": round(w_post, 2)},
    ]).to_csv(APP_DIR / "night_waterfall.csv", index=False)

    # 3. Copy compact summary CSVs & JSONs so Streamlit reads the EXACT same files as report/report.pdf
    copy_files = [
        "phase1_cleaning_log.csv",
        "phase1_extra_checks.json",
        "phase2_by_day_night.csv",
        "phase2_sensitivity.csv",
        "phase2_breakeven.csv",
        "phase2_city_breakeven_control_scaled.csv",
        "phase2_by_city_hour_band.csv",
        "phase2_summary.json",
        "phase2_accounting_scenarios.csv",
        "phase2_q6_q7_by_scenario.csv",
        "phase2_store_night_summary.json",
        "store_night_fact.parquet",
        "phase3_answers.csv",
        "phase4_balance.csv",
        "phase4_experiment_effects.csv",
        "phase4_novelty_weekly.csv",
        "phase4_night_launch_did.csv",
        "phase4_night_launch_weekly.csv",
        "phase4_summary.json",
        "phase4_guardrails.csv",
        "phase4_exploratory_city_effects.csv",
        "phase4_mde.csv",
        "phase4_did_event_study.csv",
        "phase6_city_sensitivity_rs25.csv",
        "phase6_hub_consolidation.csv",
        "phase6_city_breakeven_fee.csv",
        "bonus1_adoption_funnel.csv",
        "bonus1_night_freq_dist.csv",
        "bonus1_cohorts.csv",
        "bonus1_cross_daypart.csv",
        "bonus1_customer_summary.csv",
        "bonus1_risk_set_cohorts.csv",
        "bonus1_summary.json",
        "bonus2_backtest_daily.csv",
        "bonus2_model_comparison.csv",
        "bonus2_forecast_daily.csv",
        "bonus2_history_and_forecast.csv",
        "bonus2_forecast_summary.csv",
        "bonus2_summary.json",
        "bonus3_ai_eval.csv",
        "bonus3_ai_eval_summary.json",
    ]
    for f in copy_files:
        src = PROC_DIR / f
        if src.exists():
            shutil.copy2(src, APP_DIR / f)

    # Print sizes so we confirm small footprint for Streamlit Community Cloud
    total_bytes = 0
    print("=== data/app/ contents ===")
    for p in sorted(APP_DIR.iterdir()):
        sz = p.stat().st_size
        total_bytes += sz
        print(f"  {p.name:42s} {sz/1024:8.1f} KB")
    print(f"TOTAL data/app/ size: {total_bytes / (1024 * 1024):.2f} MB")


if __name__ == "__main__":
    build_app_data()
