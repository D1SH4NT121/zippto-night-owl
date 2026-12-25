"""Phase 7: Pure deterministic Business Decision Simulator engine.

Validates every input, avoids zero-division errors, never alters historical data,
and NEVER invents a price-elasticity curve for untested delivery fees.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any
import math
import pandas as pd

from src.accounting import SCENARIO_META


@dataclass(frozen=True)
class SimParams:
    city: str  # 'ALL 4 CITIES' or specific city
    delivery_fee_inr: float = 25.0
    orders_per_store_night: float = 32.75
    operating_hubs: int = 4  # per city (1..4) or total (1..16) for ALL 4 CITIES
    demand_retention_pct: float = 100.0  # 0..150%
    goods_margin_pct: float = 22.0  # 0..60%
    rider_cost_inr: float = 58.0  # >=0
    packaging_cost_inr: float = 7.0  # >=0
    fixed_cost_per_store_night_inr: float = 2300.0  # >=0
    refund_scenario: str = "refund_adjusted"  # literal_cost_sheet | refund_adjusted | full_refund_liability
    cancel_incurs_cost: bool = False
    duration_weeks: int = 4  # 1..52


def _validate_params(p: SimParams) -> None:
    if p.delivery_fee_inr < 0 or p.delivery_fee_inr > 500:
        raise ValueError("Delivery fee must be between ₹0 and ₹500.")
    if p.orders_per_store_night < 0 or p.orders_per_store_night > 500:
        raise ValueError("Orders per store-night must be between 0 and 500.")
    if p.operating_hubs < 1 or p.operating_hubs > 16:
        raise ValueError("Operating hubs must be between 1 and 16.")
    if p.demand_retention_pct < 0 or p.demand_retention_pct > 200:
        raise ValueError("Demand retention % must be between 0% and 200%.")
    if p.goods_margin_pct < 0 or p.goods_margin_pct > 60:
        raise ValueError("Goods margin % must be between 0% and 60%.")
    if p.rider_cost_inr < 0 or p.packaging_cost_inr < 0 or p.fixed_cost_per_store_night_inr < 0:
        raise ValueError("Costs cannot be negative.")
    if p.duration_weeks < 1 or p.duration_weeks > 52:
        raise ValueError("Duration must be between 1 and 52 weeks.")
    if p.refund_scenario not in SCENARIO_META:
        raise ValueError(f"Unknown refund scenario: {p.refund_scenario}")


def load_city_baselines(orders: pd.DataFrame, stores: pd.DataFrame | None = None) -> dict[str, dict[str, float]]:
    """Compute exact observed post-launch baseline inputs using canonical night-enabled stores dimension."""
    from pathlib import Path
    if stores is None:
        st_path = Path(__file__).resolve().parents[1] / "data" / "processed" / "stores_clean.parquet"
        if st_path.exists():
            stores = pd.read_parquet(st_path)

    night = orders[orders["is_night"] & orders["is_post_launch"]].copy()
    if stores is not None:
        ns_df = stores[stores["night_enabled"]].copy()
        city_list = sorted(ns_df["city"].unique())
        store_counts = {"ALL 4 CITIES": int(ns_df["store_id"].nunique())}
        for c in city_list:
            store_counts[c] = int(ns_df.loc[ns_df["city"] == c, "store_id"].nunique())
    else:
        city_list = sorted(night["city"].unique())
        store_counts = {"ALL 4 CITIES": int(night["store_id"].nunique())}
        for c in city_list:
            store_counts[c] = int(night.loc[night["city"] == c, "store_id"].nunique())

    out: dict[str, dict[str, float]] = {}
    for label, sub in [("ALL 4 CITIES", night)] + [(c, night[night["city"] == c]) for c in city_list]:
        d = sub[sub["is_delivered"]]
        canc = sub[sub["is_cancelled"]]
        n_d = len(d)
        n_stores = store_counts[label]
        cancel_ratio_per_deliv = len(canc) / n_d if n_d > 0 else 0.0
        out[label] = {
            "n_stores": float(n_stores),
            "delivered_orders": float(n_d),
            "avg_gmv": float(d["gmv"].mean()) if n_d > 0 else 0.0,
            "avg_discount": float(d["discount"].mean()) if n_d > 0 else 0.0,
            "avg_refund_abs": float(d["refund_gmv"].abs().mean()) if n_d > 0 else 0.0,
            "avg_fee_observed": float(d["delivery_fee"].mean()) if n_d > 0 else 0.0,
            "obs_deliv_per_sn": float(n_d / (n_stores * 56)) if n_stores > 0 else 0.0,
            "cancel_ratio_per_deliv": cancel_ratio_per_deliv,
        }
    return out


def simulate_scenario(
    params: SimParams,
    baseline: dict[str, float],
    reference_cm_post: float | None = None,
) -> dict[str, Any]:
    """Run deterministic financial simulation using explicit user inputs & observed basket baseline."""
    _validate_params(params)

    days = params.duration_weeks * 7
    hubs = params.operating_hubs
    base_stores = max(int(baseline["n_stores"]), 1)
    # Retention scales the total city demand pool relative to the base store count
    base_total_deliv_per_night = params.orders_per_store_night * base_stores
    eff_total_deliv_per_night = base_total_deliv_per_night * (params.demand_retention_pct / 100.0)
    total_store_nights = hubs * days
    total_deliv = eff_total_deliv_per_night * days
    eff_deliv_per_hub_night = eff_total_deliv_per_night / hubs if hubs > 0 else 0.0

    gm = params.goods_margin_pct / 100.0
    avg_gmv = baseline["avg_gmv"]
    avg_disc = baseline["avg_discount"]
    avg_ref_abs = baseline["avg_refund_abs"]

    meta = SCENARIO_META[params.refund_scenario]
    base_goods_per_d = gm * (avg_gmv - avg_disc)
    if meta["ignore_refunds"]:
        ref_adj_per_d = 0.0
    elif meta["full_refund_lost"]:
        ref_adj_per_d = -avg_ref_abs
    else:
        ref_adj_per_d = -gm * avg_ref_abs

    net_rev_per_d = base_goods_per_d + params.delivery_fee_inr + ref_adj_per_d
    var_cost_per_d = params.rider_cost_inr + params.packaging_cost_inr
    if params.cancel_incurs_cost:
        var_cost_per_d += baseline["cancel_ratio_per_deliv"] * (params.rider_cost_inr + params.packaging_cost_inr)

    cm_pre_per_d = net_rev_per_d - var_cost_per_d
    total_rev = net_rev_per_d * total_deliv
    total_var = var_cost_per_d * total_deliv
    cm_pre_total = cm_pre_per_d * total_deliv
    fixed_total = params.fixed_cost_per_store_night_inr * total_store_nights
    cm_post_total = cm_pre_total - fixed_total

    cm_post_per_d = (cm_post_total / total_deliv) if total_deliv > 0 else None
    be_vol = (params.fixed_cost_per_store_night_inr / cm_pre_per_d) if cm_pre_per_d > 0 else None
    ex_fee_cm_pre_per_d = cm_pre_per_d - params.delivery_fee_inr
    be_fee = (
        (params.fixed_cost_per_store_night_inr / eff_deliv_per_hub_night - ex_fee_cm_pre_per_d)
        if eff_deliv_per_hub_night > 0 else None
    )

    is_feasible = be_vol is not None and total_deliv >= 0
    delta_vs_ref = (cm_post_total - reference_cm_post) if reference_cm_post is not None else None

    return {
        "city": params.city,
        "duration_weeks": params.duration_weeks,
        "days": days,
        "operating_hubs": hubs,
        "store_nights": total_store_nights,
        "delivered_orders": round(total_deliv, 1),
        "deliv_per_hub_night": round(eff_deliv_per_hub_night, 2),
        "net_revenue": round(total_rev, 2),
        "variable_costs": round(total_var, 2),
        "fixed_costs": round(fixed_total, 2),
        "cm_pre_total": round(cm_pre_total, 2),
        "cm_post_total": round(cm_post_total, 2),
        "cm_pre_per_deliv": round(cm_pre_per_d, 2),
        "cm_post_per_deliv": round(cm_post_per_d, 2) if cm_post_per_d is not None else None,
        "breakeven_orders_per_hub_night": round(be_vol, 1) if be_vol is not None else None,
        "breakeven_fee_inr": round(be_fee, 2) if be_fee is not None else None,
        "delta_vs_reference_inr": round(delta_vs_ref, 2) if delta_vs_ref is not None else None,
        "is_feasible": is_feasible,
        "breaks_even": bool(cm_post_total >= 0),
        "hub_sla_warning": hubs < base_stores,
        "untested_fee_warning": params.delivery_fee_inr not in (0.0, 25.0),
    }


def build_preset_comparison(
    city: str,
    baseline: dict[str, float],
    ctrl_ss_orders_per_sn: float,
    duration_weeks: int = 4,
    refund_scenario: str = "refund_adjusted",
) -> pd.DataFrame:
    """Return 5 standard comparison scenarios: Historical, Proposed (₹25), Pessimistic, Expected, Optimistic."""
    n_stores = int(baseline["n_stores"])
    obs_sn = float(baseline["obs_deliv_per_sn"])
    obs_fee = float(baseline["avg_fee_observed"])

    hist_p = SimParams(
        city=city, delivery_fee_inr=obs_fee, orders_per_store_night=obs_sn,
        operating_hubs=n_stores, refund_scenario=refund_scenario, duration_weeks=duration_weeks,
    )
    hist_res = simulate_scenario(hist_p, baseline)
    ref_cm = hist_res["cm_post_total"]

    hub_pilot_n = max(1, n_stores // 2)
    presets = [
        ("Historical observed (blended fee)", hist_p),
        ("Proposed / Expected (₹25, W5–W8 paying rate)", SimParams(
            city=city, delivery_fee_inr=25.0, orders_per_store_night=ctrl_ss_orders_per_sn,
            operating_hubs=n_stores, refund_scenario=refund_scenario, duration_weeks=duration_weeks,
        )),
        (f"Hub pilot ({hub_pilot_n} hubs, 85% retention @ ₹25)", SimParams(
            city=city, delivery_fee_inr=25.0, orders_per_store_night=ctrl_ss_orders_per_sn,
            operating_hubs=hub_pilot_n, demand_retention_pct=85.0, refund_scenario=refund_scenario, duration_weeks=duration_weeks,
        )),
        ("Pessimistic (₹25, full refund + cancel cost, −10% vol)", SimParams(
            city=city, delivery_fee_inr=25.0, orders_per_store_night=ctrl_ss_orders_per_sn * 0.90,
            operating_hubs=n_stores, refund_scenario="full_refund_liability", cancel_incurs_cost=True, duration_weeks=duration_weeks,
        )),
        ("Optimistic (₹30 conditional test, +5% vol)", SimParams(
            city=city, delivery_fee_inr=30.0, orders_per_store_night=ctrl_ss_orders_per_sn * 1.05,
            operating_hubs=n_stores, refund_scenario=refund_scenario, duration_weeks=duration_weeks,
        )),
    ]
    rows = []
    for label, p in presets:
        res = simulate_scenario(p, baseline, reference_cm_post=ref_cm)
        res["scenario_label"] = label
        rows.append(res)
    return pd.DataFrame(rows)
