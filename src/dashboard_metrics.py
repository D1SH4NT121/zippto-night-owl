"""Shared KPI aggregation and Indian-formatting helpers for app/streamlit_app.py and tests/test_dashboard.py."""
from __future__ import annotations

from typing import Any
import math
import pandas as pd


def fmt_indian_num(value: float | int, decimals: int = 0) -> str:
    """Format a number using the Indian numbering system (lakhs/crores, e.g. 12,34,567.89)."""
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return "—"
    sign = "-" if value < 0 else ""
    abs_val = abs(float(value))
    if decimals > 0:
        s = f"{abs_val:.{decimals}f}"
        int_part, dec_part = s.split(".")
        dec_suffix = "." + dec_part
    else:
        int_part = f"{abs_val:.0f}"
        dec_suffix = ""
    if len(int_part) <= 3:
        grouped = int_part
    else:
        last3 = int_part[-3:]
        rest = int_part[:-3]
        chunks = []
        while len(rest) > 2:
            chunks.insert(0, rest[-2:])
            rest = rest[:-2]
        if rest:
            chunks.insert(0, rest)
        grouped = ",".join(chunks) + "," + last3
    return f"{sign}{grouped}{dec_suffix}"


def fmt_inr(value: float | int, decimals: int = 0) -> str:
    """Format a currency amount in INR with rupee symbol and Indian comma grouping."""
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return "—"
    sign = "-" if value < 0 else ""
    return f"{sign}₹{fmt_indian_num(abs(float(value)), decimals=decimals)}"


def filter_cube(
    cube: pd.DataFrame,
    cities: list[str] | None = None,
    hour_bands: list[str] | None = None,
    weeks: list[int] | None = None,
    exp_groups: list[str] | None = None,
) -> pd.DataFrame:
    df = cube
    if cities is not None:
        df = df[df["city"].isin(cities)]
    if hour_bands is not None:
        df = df[df["hour_band"].isin(hour_bands)]
    if weeks is not None:
        df = df[df["week_num"].isin(weeks)]
    if exp_groups is not None:
        df = df[df["experiment_group"].isin(exp_groups)]
    return df


def filter_cust_repeat(
    cust_slice: pd.DataFrame,
    cities: list[str] | None = None,
    hour_bands: list[str] | None = None,
    weeks: list[int] | None = None,
    exp_groups: list[str] | None = None,
) -> pd.DataFrame:
    df = cust_slice
    if cities is not None:
        df = df[df["city"].isin(cities)]
    if hour_bands is not None:
        df = df[df["hour_band"].isin(hour_bands)]
    if weeks is not None:
        df = df[df["week_num"].isin(weeks)]
    if exp_groups is not None:
        df = df[df["experiment_group"].isin(exp_groups)]
    return df


def compute_kpis(cube_f: pd.DataFrame, cust_f: pd.DataFrame) -> dict[str, Any]:
    """Compute exact dashboard KPIs from filtered cubes. Safe on empty selections."""
    if cube_f.empty or int(cube_f["delivered_orders"].sum()) == 0:
        return {
            "empty": True,
            "placed_orders": int(cube_f["placed_orders"].sum()) if not cube_f.empty else 0,
            "delivered_orders": 0,
            "cancelled_orders": int(cube_f["cancelled_orders"].sum()) if not cube_f.empty else 0,
            "gross_gmv": 0.0,
            "net_gmv": 0.0,
            "aov_gross": 0.0,
            "cm_pre_per_deliv": 0.0,
            "cm_post_per_deliv": 0.0,
            "cm_pre_total": 0.0,
            "night_store_cost": 0.0,
            "cm_post_total": 0.0,
            "on_time_pct": 0.0,
            "repeat_rate_pct": 0.0,
            "active_customers": 0,
            "repeat_customers": 0,
            "cancel_rate_pct": 0.0,
        }

    placed = int(cube_f["placed_orders"].sum())
    deliv = int(cube_f["delivered_orders"].sum())
    canc = int(cube_f["cancelled_orders"].sum())
    on_time = int(cube_f["on_time_orders"].sum())
    gross_gmv = float(cube_f["gross_gmv"].sum())
    net_gmv = float(cube_f["net_gmv"].sum())
    cm_pre = float(cube_f["cm_pre_total"].sum())
    night_cost = float(cube_f["night_store_cost"].sum())
    cm_post = float(cube_f["cm_post_total"].sum())

    if cust_f.empty:
        active_custs, repeat_custs, repeat_rate = 0, 0, 0.0
    else:
        per_cust = cust_f.groupby("cust_int", observed=True)["deliv_n"].sum()
        active_custs = int(len(per_cust))
        repeat_custs = int((per_cust >= 2).sum())
        repeat_rate = (repeat_custs / active_custs * 100.0) if active_custs > 0 else 0.0

    return {
        "empty": False,
        "placed_orders": placed,
        "delivered_orders": deliv,
        "cancelled_orders": canc,
        "cancel_rate_pct": round(canc / placed * 100.0, 2) if placed > 0 else 0.0,
        "gross_gmv": round(gross_gmv, 2),
        "net_gmv": round(net_gmv, 2),
        "aov_gross": round(gross_gmv / deliv, 2),
        "cm_pre_per_deliv": round(cm_pre / deliv, 2),
        "cm_post_per_deliv": round(cm_post / deliv, 2),
        "cm_pre_total": round(cm_pre, 2),
        "night_store_cost": round(night_cost, 2),
        "cm_post_total": round(cm_post, 2),
        "on_time_pct": round(on_time / deliv * 100.0, 2),
        "repeat_rate_pct": round(repeat_rate, 2),
        "active_customers": active_custs,
        "repeat_customers": repeat_custs,
    }
