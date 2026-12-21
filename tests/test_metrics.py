"""Assertion tests for Phase 2 unit economics (revised primary rules)."""
from __future__ import annotations

import json
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"


def test_phase2_outputs_exist() -> None:
    expected = [
        "orders_with_economics.parquet",
        "store_nights.parquet",
        "phase2_by_hour_band.csv",
        "phase2_by_day_night.csv",
        "phase2_by_city.csv",
        "phase2_by_city_day_night.csv",
        "phase2_by_city_hour_band.csv",
        "phase2_by_night_group.csv",
        "phase2_by_city_night_group.csv",
        "phase2_by_period_day_night.csv",
        "phase2_sensitivity.csv",
        "phase2_breakeven.csv",
        "phase2_city_breakeven.csv",
        "phase2_city_breakeven_control_scaled.csv",
        "phase2_summary.json",
    ]
    for f in expected:
        assert (PROC / f).exists(), f"Missing Phase 2 file: {f}"


def test_canonical_gmv_excludes_cancelled() -> None:
    orders = pd.read_parquet(PROC / "orders_with_economics.parquet")
    summary = json.loads((PROC / "phase2_summary.json").read_text(encoding="utf-8"))
    # Cancelled orders contribute Rs 0 to canonical Gross & Net GMV
    assert (orders.loc[orders["is_cancelled"], "gross_gmv_canon"] == 0.0).all()
    assert (orders.loc[orders["is_cancelled"], "net_gmv_canon"] == 0.0).all()
    deliv = orders[orders["is_delivered"]]
    assert round(float(deliv["gmv"].sum()), 2) == summary["gmv_totals_canonical"]["gross_gmv_inr"]
    assert round(float((deliv["gmv"] + deliv["refund_gmv"]).sum()), 2) == summary["gmv_totals_canonical"]["net_gmv_inr"]


def test_primary_cancelled_and_refunded_rules() -> None:
    orders = pd.read_parquet(PROC / "orders_with_economics.parquet")
    canc = orders[orders["is_cancelled"]]
    # Primary: cancelled = no rev, no rider, no packaging, no night cost
    assert (canc["net_revenue"] == 0.0).all()
    assert (canc["rider_cost_applied"] == 0.0).all()
    assert (canc["packaging_cost_applied"] == 0.0).all()
    assert (canc["night_store_cost_applied"] == 0.0).all()
    assert (canc["cm_post_night_cost"] == 0.0).all()

    # Primary refunded: 22% * (gmv - discount + refund_gmv) + fee
    ref = orders[orders["has_refund"]]
    expected_rev = 0.22 * (ref["gmv"] - ref["discount"] + ref["refund_gmv"]) + ref["delivery_fee"]
    assert (ref["net_revenue"] - expected_rev).abs().max() < 1e-9
    assert (ref["rider_cost_applied"] == ref["rider_cost"]).all()
    assert (ref["packaging_cost_applied"] == 7.0).all()


def test_night_store_cost_spread_over_delivered() -> None:
    orders = pd.read_parquet(PROC / "orders_with_economics.parquet")
    sn = pd.read_parquet(PROC / "store_nights.parquet")
    assert len(sn) == 16 * 56
    assert round(float(sn["store_night_fixed_cost"].sum()), 2) == 2_060_800.0
    assert round(float(orders["night_store_cost_applied"].sum()), 2) == 2_060_800.0
    # Day orders carry zero night store cost
    assert (orders.loc[~orders["is_night"], "night_store_cost_applied"] == 0.0).all()
    # Every store-night sums to exactly Rs 2,300
    sn_sum = orders.loc[orders["is_night"] & orders["is_delivered"]].groupby(["order_date_ist", "store_id"])["night_store_cost_applied"].sum()
    assert len(sn_sum) == 896
    assert (sn_sum - 2300.0).abs().max() < 1e-6


def test_table_reconciliation_and_duckdb_sql() -> None:
    import duckdb

    orders = pd.read_parquet(PROC / "orders_with_economics.parquet")
    total_cm_post = round(float(orders["cm_post_night_cost"].sum()), 2)
    total_deliv = int(orders["is_delivered"].sum())
    for fname in ["phase2_by_hour_band.csv", "phase2_by_day_night.csv", "phase2_by_city.csv", "phase2_by_city_day_night.csv"]:
        df = pd.read_csv(PROC / fname)
        assert int(df["delivered_orders"].sum()) == total_deliv, f"Delivered mismatch in {fname}"
        assert abs(round(float(df["cm_post_total"].sum()), 2) - total_cm_post) <= 0.05, f"CM post mismatch in {fname}"

    # Execute actual DuckDB SQL file and confirm exact match against pandas CSV
    con = duckdb.connect()
    con.execute(f"CREATE VIEW orders_econ AS SELECT * FROM read_parquet('{(PROC / 'orders_with_economics.parquet').as_posix()}')")
    con.execute(f"CREATE VIEW store_nights AS SELECT * FROM read_parquet('{(PROC / 'store_nights.parquet').as_posix()}')")
    sql_lines = [ln for ln in (ROOT / "sql" / "phase2_unit_economics.sql").read_text(encoding="utf-8").splitlines() if not ln.strip().startswith("--")]
    stmts = [s.strip() for s in "\n".join(sql_lines).split(";") if s.strip()]
    sql_band = con.execute(stmts[0]).df()
    py_band = pd.read_csv(PROC / "phase2_by_hour_band.csv")
    assert list(sql_band["hour_band"]) == list(py_band["hour_band"])
    assert (sql_band["cm_post_total"] - py_band["cm_post_total"]).abs().max() < 0.02
    sql_sn = con.execute(stmts[2]).df()
    assert int(sql_sn.iloc[0]["total_store_nights"]) == 896
    assert float(sql_sn.iloc[0]["total_night_store_cost"]) == 2_060_800.0


def run_all() -> None:
    tests = [
        test_phase2_outputs_exist,
        test_canonical_gmv_excludes_cancelled,
        test_primary_cancelled_and_refunded_rules,
        test_night_store_cost_spread_over_delivered,
        test_table_reconciliation_and_duckdb_sql,
    ]
    for t in tests:
        t()
        print(f"PASS: {t.__name__}")
    print(f"\nAll {len(tests)} Phase 2 assertion tests passed (including DuckDB SQL match).")


if __name__ == "__main__":
    run_all()
