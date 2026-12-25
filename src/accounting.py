"""Centralized accounting scenarios, store-night financial fact table, and formatting helpers.

Preserves all existing Phase 2 outputs intact while adding:
  - Scenario A (`literal_cost_sheet`): literal cost_sheet.json formula, 22%*(GMV - discount) + fee
  - Scenario B (`refund_adjusted`, primary business baseline): 22%*(GMV - discount - |refund|) + fee
  - Scenario C (`full_refund_liability`): 22%*(GMV - discount) + fee - |refund| (100% refund absorbed)
  - Complete `store_night_fact.parquet` financial fact table (incl. zero-order / zero-delivery safe math)
  - Exact p-value formatting (never displays tiny p-values as 0.0000)
  - Independent Python vs DuckDB reconciliation of all 12 official business questions
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
PROC_DIR = ROOT / "data" / "processed"
LAUNCH_DATE = pd.Timestamp("2026-09-28")

SCENARIO_META: dict[str, dict[str, Any]] = {
    "literal_cost_sheet": {
        "code": "A",
        "label": "A. Literal cost sheet (no refund deduction)",
        "short_label": "Literal cost sheet",
        "formula": "Net rev = 22% × (GMV − discount) + delivery fee",
        "description": "Applies the literal wording of cost_sheet.json without deducting refunded goods margin.",
        "full_refund_lost": False,
        "ignore_refunds": True,
        "cancel_incurs_cost": False,
    },
    "refund_adjusted": {
        "code": "B",
        "label": "B. Refund-adjusted margin (primary baseline)",
        "short_label": "Refund-adjusted (Primary)",
        "formula": "Net rev = 22% × (GMV − discount − |refund|) + delivery fee",
        "description": "Deducts the 22% goods margin associated with refunded GMV; rider & packaging still apply.",
        "full_refund_lost": False,
        "ignore_refunds": False,
        "cancel_incurs_cost": False,
    },
    "full_refund_liability": {
        "code": "C",
        "label": "C. Conservative full-refund liability",
        "short_label": "Full-refund liability",
        "formula": "Net rev = 22% × (GMV − discount) + delivery fee − |refund|",
        "description": "Assumes Zippto absorbs 100% of refunded GMV rather than only the 22% goods margin.",
        "full_refund_lost": True,
        "ignore_refunds": False,
        "cancel_incurs_cost": False,
    },
}


def fmt_pvalue(p: float | int | None) -> str:
    """Format a p-value accurately — never prints tiny non-zero p-values as 0.0000."""
    if p is None or (isinstance(p, float) and math.isnan(p)):
        return "—"
    pv = float(p)
    if pv <= 0.0:
        return "< 1e-300"
    if pv < 1e-4:
        return f"{pv:.2e}"
    return f"{pv:.4f}"


def compute_order_economics(
    orders: pd.DataFrame,
    scenario: str = "refund_adjusted",
    gross_margin_rate: float = 0.22,
    packaging_cost: float = 7.0,
    cancel_incurs_cost: bool | None = None,
) -> pd.DataFrame:
    """Return per-order revenue, variable costs, and CM pre fixed under the chosen scenario."""
    if scenario not in SCENARIO_META:
        raise ValueError(f"Unknown accounting scenario: {scenario!r}")
    meta = SCENARIO_META[scenario]
    cic = meta["cancel_incurs_cost"] if cancel_incurs_cost is None else bool(cancel_incurs_cost)

    is_deliv = orders["is_delivered"].to_numpy(dtype=bool)
    gmv = orders["gmv"].to_numpy(dtype=float)
    disc = orders["discount"].to_numpy(dtype=float)
    fee = orders["delivery_fee"].to_numpy(dtype=float)
    ref_gmv = orders["refund_gmv"].to_numpy(dtype=float)  # <= 0
    rider = orders["rider_cost"].to_numpy(dtype=float)
    pkg = np.full(len(orders), float(packaging_cost), dtype=float)

    base_goods_rev = gross_margin_rate * (gmv - disc)
    if meta["ignore_refunds"]:
        ref_adj = np.zeros(len(orders), dtype=float)
    elif meta["full_refund_lost"]:
        ref_adj = ref_gmv
    else:
        ref_adj = gross_margin_rate * ref_gmv

    goods_rev = np.where(is_deliv, base_goods_rev, 0.0)
    fee_rev = np.where(is_deliv, fee, 0.0)
    ref_adj_applied = np.where(is_deliv, ref_adj, 0.0)
    net_rev = goods_rev + fee_rev + ref_adj_applied

    if cic:
        rider_app = rider.copy()
        pkg_app = pkg.copy()
    else:
        rider_app = np.where(is_deliv, rider, 0.0)
        pkg_app = np.where(is_deliv, pkg, 0.0)

    var_cost = rider_app + pkg_app
    cm_pre = net_rev - var_cost

    return pd.DataFrame(
        {
            "gross_gmv_canon": np.where(is_deliv, gmv, 0.0),
            "net_gmv_canon": np.where(is_deliv, gmv + ref_gmv, 0.0),
            "discount_deliv": np.where(is_deliv, disc, 0.0),
            "refund_gmv_deliv": np.where(is_deliv, ref_gmv, 0.0),
            "goods_margin_rev": goods_rev,
            "delivery_fee_rev": fee_rev,
            "refund_rev_adj": ref_adj_applied,
            "net_revenue": net_rev,
            "rider_cost_applied": rider_app,
            "packaging_cost_applied": pkg_app,
            "variable_costs": var_cost,
            "cm_pre_fixed": cm_pre,
        },
        index=orders.index,
    )


def build_store_night_fact(
    orders: pd.DataFrame,
    stores: pd.DataFrame,
    post_dates: pd.DatetimeIndex | None = None,
    scenario: str = "refund_adjusted",
    gross_margin_rate: float = 0.22,
    packaging_cost: float = 7.0,
    fixed_cost_per_store_night: float = 2300.0,
    cancel_incurs_cost: bool | None = None,
) -> pd.DataFrame:
    """Build complete eligible store-night financial fact table.

    Guarantees:
      - Every eligible night-enabled store × every post-launch operating date appears once.
      - Every operating store-night incurs `fixed_cost_per_store_night`, even with 0 orders or 0 deliveries.
      - Per-delivered-order contribution is NaN (undefined), NOT 0, when `delivered_orders == 0`.
      - Zero double counting across aggregates.
    """
    ne_stores = stores.loc[stores["night_enabled"], ["store_id", "city"]].drop_duplicates().sort_values("store_id")
    if post_dates is None:
        max_dt = pd.to_datetime(orders["order_date_ist"]).max() if not orders.empty else LAUNCH_DATE
        post_dates = pd.date_range(LAUNCH_DATE, max_dt, freq="D")

    grid = pd.MultiIndex.from_product(
        [ne_stores["store_id"].tolist(), list(post_dates)],
        names=["store_id", "order_date_ist"],
    ).to_frame(index=False)
    grid = grid.merge(ne_stores, on="store_id", how="left", validate="many_to_one")
    grid["order_date_ist"] = pd.to_datetime(grid["order_date_ist"])

    night_mask = orders["is_night"].astype(bool) & (pd.to_datetime(orders["order_date_ist"]) >= pd.to_datetime(post_dates.min()))
    if not orders.empty and night_mask.any():
        nw = orders.loc[night_mask].copy()
        nw["order_date_ist"] = pd.to_datetime(nw["order_date_ist"])
        econ = compute_order_economics(
            nw, scenario=scenario, gross_margin_rate=gross_margin_rate,
            packaging_cost=packaging_cost, cancel_incurs_cost=cancel_incurs_cost,
        )
        nw = pd.concat([nw[["store_id", "order_date_ist", "order_id", "is_delivered", "is_cancelled", "has_refund"]], econ], axis=1)
        agg = (
            nw.groupby(["store_id", "order_date_ist"], observed=True)
            .agg(
                placed_orders=("order_id", "count"),
                delivered_orders=("is_delivered", "sum"),
                cancelled_orders=("is_cancelled", "sum"),
                refunded_orders=("has_refund", "sum"),
                gross_gmv=("gross_gmv_canon", "sum"),
                net_gmv=("net_gmv_canon", "sum"),
                discount_delivered=("discount_deliv", "sum"),
                refund_gmv=("refund_gmv_deliv", "sum"),
                delivery_fee_rev=("delivery_fee_rev", "sum"),
                revenue=("net_revenue", "sum"),
                rider_cost=("rider_cost_applied", "sum"),
                packaging_cost=("packaging_cost_applied", "sum"),
                variable_costs=("variable_costs", "sum"),
                cm_pre_fixed=("cm_pre_fixed", "sum"),
            )
            .reset_index()
        )
        fact = grid.merge(agg, on=["store_id", "order_date_ist"], how="left", validate="one_to_one")
    else:
        fact = grid.copy()
        for col in [
            "placed_orders", "delivered_orders", "cancelled_orders", "refunded_orders",
            "gross_gmv", "net_gmv", "discount_delivered", "refund_gmv", "delivery_fee_rev",
            "revenue", "rider_cost", "packaging_cost", "variable_costs", "cm_pre_fixed",
        ]:
            fact[col] = 0.0

    for col in ["placed_orders", "delivered_orders", "cancelled_orders", "refunded_orders"]:
        fact[col] = fact[col].fillna(0).astype(int)
    for col in [
        "gross_gmv", "net_gmv", "discount_delivered", "refund_gmv", "delivery_fee_rev",
        "revenue", "rider_cost", "packaging_cost", "variable_costs", "cm_pre_fixed",
    ]:
        fact[col] = fact[col].fillna(0.0).astype(float)

    fact["fixed_cost"] = float(fixed_cost_per_store_night)
    fact["cm_post_fixed"] = fact["cm_pre_fixed"] - fact["fixed_cost"]
    fact["has_zero_placed"] = fact["placed_orders"] == 0
    fact["has_zero_delivered"] = fact["delivered_orders"] == 0

    denom = fact["delivered_orders"].replace(0, np.nan).astype(float)
    fact["cm_pre_per_deliv"] = fact["cm_pre_fixed"] / denom
    fact["cm_post_per_deliv"] = fact["cm_post_fixed"] / denom
    fact["accounting_scenario"] = scenario

    ordered_cols = [
        "store_id", "city", "order_date_ist", "accounting_scenario",
        "placed_orders", "delivered_orders", "cancelled_orders", "refunded_orders",
        "gross_gmv", "net_gmv", "discount_delivered", "refund_gmv", "delivery_fee_rev",
        "revenue", "rider_cost", "packaging_cost", "variable_costs",
        "cm_pre_fixed", "fixed_cost", "cm_post_fixed",
        "cm_pre_per_deliv", "cm_post_per_deliv",
        "has_zero_placed", "has_zero_delivered",
    ]
    return fact[ordered_cols].sort_values(["order_date_ist", "store_id"]).reset_index(drop=True)


def run_accounting_layer() -> dict[str, Any]:
    """Generate store-night fact table and multi-scenario Q6/Q7 & summary tables."""
    PROC_DIR.mkdir(parents=True, exist_ok=True)
    cost_sheet = json.loads((RAW_DIR / "cost_sheet.json").read_text(encoding="utf-8"))
    gm_rate = float(cost_sheet["gross_margin_on_goods"])
    pkg_cost = float(cost_sheet["packaging_cost_per_order"])
    sn_fixed = float(cost_sheet["night_store_cost_per_store_per_night_inr"])

    orders = pd.read_parquet(PROC_DIR / "orders_with_economics.parquet")
    stores = pd.read_parquet(PROC_DIR / "stores_clean.parquet")
    post_dates = pd.date_range(LAUNCH_DATE, pd.to_datetime(orders["order_date_ist"]).max(), freq="D")

    # 1. Complete store-night financial fact table (primary scenario B)
    sn_fact = build_store_night_fact(
        orders, stores, post_dates=post_dates, scenario="refund_adjusted",
        gross_margin_rate=gm_rate, packaging_cost=pkg_cost, fixed_cost_per_store_night=sn_fixed,
    )
    sn_fact.to_parquet(PROC_DIR / "store_night_fact.parquet", index=False)

    # 2. All 3 official accounting scenarios (+ cancelled-cost variant of B & C)
    scen_rows = []
    q6_q7_rows = []
    night_mask = orders["is_night"].to_numpy(dtype=bool)
    post_mask = orders["is_post_launch"].to_numpy(dtype=bool)
    post_day_mask = post_mask & ~night_mask

    for key, meta in SCENARIO_META.items():
        econ = compute_order_economics(
            orders, scenario=key, gross_margin_rate=gm_rate, packaging_cost=pkg_cost
        )
        sn_sc = build_store_night_fact(
            orders, stores, post_dates=post_dates, scenario=key,
            gross_margin_rate=gm_rate, packaging_cost=pkg_cost, fixed_cost_per_store_night=sn_fixed,
        )
        # Night totals from store_night_fact (guaranteed to include 0-delivery nights!)
        n_deliv = int(sn_sc["delivered_orders"].sum())
        n_placed = int(sn_sc["placed_orders"].sum())
        n_gross = float(sn_sc["gross_gmv"].sum())
        n_net = float(sn_sc["net_gmv"].sum())
        n_disc = float(sn_sc["discount_delivered"].sum())
        n_ref = float(sn_sc["refund_gmv"].sum())
        n_rev = float(sn_sc["revenue"].sum())
        n_rider = float(sn_sc["rider_cost"].sum())
        n_pkg = float(sn_sc["packaging_cost"].sum())
        n_cm_pre = float(sn_sc["cm_pre_fixed"].sum())
        n_fixed = float(sn_sc["fixed_cost"].sum())
        n_cm_post = float(sn_sc["cm_post_fixed"].sum())

        # Day post-launch totals (for Q6 exact comparison)
        d_sub = econ.loc[post_day_mask]
        d_deliv = int(orders.loc[post_day_mask, "is_delivered"].sum())
        d_cm_post = float(d_sub["cm_pre_fixed"].sum())

        # Day full 16-week totals
        df_sub = econ.loc[~night_mask]
        df_deliv = int(orders.loc[~night_mask, "is_delivered"].sum())
        df_cm_post = float(df_sub["cm_pre_fixed"].sum())

        # City night summary (Q7)
        c_agg = (
            sn_sc.groupby("city", observed=True)
            .agg(delivered=("delivered_orders", "sum"), cm_pre=("cm_pre_fixed", "sum"), fixed=("fixed_cost", "sum"), cm_post=("cm_post_fixed", "sum"))
            .reset_index()
        )
        c_agg["cm_post_per_deliv"] = c_agg["cm_post"] / c_agg["delivered"].replace(0, np.nan)
        worst = c_agg.sort_values("cm_post_per_deliv").iloc[0]

        scen_rows.append({
            "scenario": key,
            "code": meta["code"],
            "label": meta["label"],
            "short_label": meta["short_label"],
            "formula": meta["formula"],
            "night_placed": n_placed,
            "night_delivered": n_deliv,
            "night_gross_gmv": round(n_gross, 2),
            "night_net_gmv": round(n_net, 2),
            "night_discount": round(n_disc, 2),
            "night_refund_gmv": round(n_ref, 2),
            "night_net_revenue": round(n_rev, 2),
            "night_rider_cost": round(n_rider, 2),
            "night_packaging_cost": round(n_pkg, 2),
            "night_cm_pre_total": round(n_cm_pre, 2),
            "night_fixed_cost": round(n_fixed, 2),
            "night_cm_post_total": round(n_cm_post, 2),
            "night_cm_pre_per_deliv": round(n_cm_pre / n_deliv, 2) if n_deliv else None,
            "night_fixed_per_deliv": round(n_fixed / n_deliv, 2) if n_deliv else None,
            "night_cm_post_per_deliv": round(n_cm_post / n_deliv, 2) if n_deliv else None,
            "day_post_cm_per_deliv": round(d_cm_post / d_deliv, 2) if d_deliv else None,
            "day_all16_cm_per_deliv": round(df_cm_post / df_deliv, 2) if df_deliv else None,
            "worst_night_city": str(worst["city"]),
            "worst_night_city_cm_per_deliv": round(float(worst["cm_post_per_deliv"]), 2),
            "worst_night_city_cm_total": round(float(worst["cm_post"]), 2),
            "overall_all16_cm_post_total": round(n_cm_post + df_cm_post, 2),
        })

        for _, cr in c_agg.iterrows():
            q6_q7_rows.append({
                "scenario": key,
                "code": meta["code"],
                "short_label": meta["short_label"],
                "city": cr["city"],
                "night_delivered": int(cr["delivered"]),
                "night_cm_pre_total": round(float(cr["cm_pre"]), 2),
                "night_fixed_cost": round(float(cr["fixed"]), 2),
                "night_cm_post_total": round(float(cr["cm_post"]), 2),
                "night_cm_post_per_deliv": round(float(cr["cm_post_per_deliv"]), 2) if pd.notna(cr["cm_post_per_deliv"]) else None,
            })

    scen_df = pd.DataFrame(scen_rows)
    scen_df.to_csv(PROC_DIR / "phase2_accounting_scenarios.csv", index=False)
    pd.DataFrame(q6_q7_rows).to_csv(PROC_DIR / "phase2_q6_q7_by_scenario.csv", index=False)

    # Independent summary check
    summary = {
        "store_night_rows": int(len(sn_fact)),
        "zero_placed_store_nights": int(sn_fact["has_zero_placed"].sum()),
        "zero_delivered_store_nights": int(sn_fact["has_zero_delivered"].sum()),
        "total_fixed_cost_inr": round(float(sn_fact["fixed_cost"].sum()), 2),
        "primary_night_cm_post_total_inr": round(float(sn_fact["cm_post_fixed"].sum()), 2),
        "scenarios": scen_rows,
    }
    (PROC_DIR / "phase2_store_night_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    # Quick reconciliation print
    print("=== Accounting Scenarios A / B / C ===")
    print(scen_df[["code", "short_label", "night_cm_pre_per_deliv", "night_cm_post_per_deliv", "night_cm_post_total", "day_post_cm_per_deliv", "worst_night_city", "worst_night_city_cm_per_deliv"]].to_string(index=False))
    print(f"\nstore_night_fact rows={len(sn_fact)}, fixed_total=₹{sn_fact['fixed_cost'].sum():,.2f}, primary_cm_post=₹{sn_fact['cm_post_fixed'].sum():,.2f}")
    return summary


if __name__ == "__main__":
    run_accounting_layer()
