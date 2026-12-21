"""Assertion tests for Phase 1 cleaned data (runnable directly or via pytest)."""
from __future__ import annotations

import json
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"


def test_phase1_outputs_exist() -> None:
    expected = [
        "orders_clean.parquet",
        "refunds_clean.parquet",
        "test_rows_quarantine.parquet",
        "customers_clean.parquet",
        "stores_clean.parquet",
        "riders_clean.parquet",
        "experiment_clean.parquet",
        "cost_rider_by_hour.parquet",
        "phase1_cleaning_log.csv",
        "phase1_extra_checks.json",
    ]
    for fname in expected:
        assert (PROC / fname).exists(), f"Missing output file: {fname}"


def test_order_uniqueness_and_no_test_or_refunds() -> None:
    orders = pd.read_parquet(PROC / "orders_clean.parquet")
    assert orders["order_id"].is_unique, "Duplicate order_id found in orders_clean!"
    assert not orders["order_id"].str.startswith("T").any(), "Test order (T-prefix) leaked into orders_clean!"
    assert not orders["customer_id"].eq("C_TEST_QA").any(), "C_TEST_QA leaked into orders_clean!"
    assert not orders["order_id"].str.endswith("-R").any(), "Refund row (-R) leaked into orders_clean!"
    assert len(orders) == 325_642, f"Unexpected clean order count: {len(orders)}"


def test_city_and_timezone_standardization() -> None:
    orders = pd.read_parquet(PROC / "orders_clean.parquet")
    expected_cities = {"Bengaluru", "Mumbai", "Gurugram", "Hyderabad"}
    assert set(orders["city"].unique()) == expected_cities, f"Unexpected cities: {orders['city'].unique()}"
    assert str(orders["created_at_ist"].dt.tz) == "Asia/Kolkata", "created_at_ist must be Asia/Kolkata!"
    assert orders["created_at_ist"].notna().all(), "Null created_at_ist found!"


def test_night_rules_and_fee_integrity() -> None:
    orders = pd.read_parquet(PROC / "orders_clean.parquet")
    night = orders[orders["is_night"]]
    # Zero pre-launch night orders
    assert (night["is_post_launch"]).all(), "Pre-launch night orders found after UTC->IST conversion!"
    # Zero non-night-enabled store night orders
    assert (night["night_enabled"]).all(), "Night orders found at night_enabled=False stores!"
    # Hours 4 and 5 closed
    assert not orders["order_hour_ist"].isin([4, 5]).any(), "Orders unexpectedly found in closed hours 04:00-05:59 IST!"
    # Fee rules spotless on real orders
    pre = orders[~orders["is_post_launch"]]
    assert (pre["delivery_fee"] == 15.0).all(), "Pre-launch fee != 15!"
    post_day = orders[orders["is_post_launch"] & ~orders["is_night"]]
    assert (post_day["delivery_fee"] == 15.0).all(), "Post-launch day fee != 15!"
    post_night_ctrl = night[night["experiment_group"] == "control"]
    post_night_trt = night[night["experiment_group"] == "free_delivery"]
    assert (post_night_ctrl["delivery_fee"] == 25.0).all(), "Post-launch control night fee != 25!"
    assert (post_night_trt["delivery_fee"] == 0.0).all(), "Post-launch free_delivery night fee != 0!"


def test_refund_reconciliation() -> None:
    orders = pd.read_parquet(PROC / "orders_clean.parquet")
    refunds = pd.read_parquet(PROC / "refunds_clean.parquet")
    assert len(refunds) == 10_005, f"Unexpected refund count: {len(refunds)}"
    assert refunds["order_id"].is_unique
    assert refunds["parent_order_id"].is_unique
    assert (refunds["refund_gmv"] < 0).all()
    assert (refunds["parent_status"] == "DELIVERED").all()
    # Totals reconcile exactly to paise
    assert round(float(orders["refund_gmv"].sum()), 2) == round(float(refunds["refund_gmv"].sum()), 2)
    assert round(float(orders["net_gmv"].sum()), 2) == round(
        float(orders["gmv"].sum() + refunds["refund_gmv"].sum()), 2
    )
    # Refunded orders must all be DELIVERED
    assert (orders.loc[orders["has_refund"], "status"] == "DELIVERED").all()


def test_status_delivery_and_numeric_bounds() -> None:
    orders = pd.read_parquet(PROC / "orders_clean.parquet")
    assert set(orders["status"].unique()) == {"DELIVERED", "CANCELLED"}
    assert orders.loc[orders["status"] == "CANCELLED", "delivered_minutes"].isna().all()
    assert orders.loc[orders["status"] == "DELIVERED", "delivered_minutes"].notna().all()
    assert (orders["gmv"] > 0).all()
    assert (orders["discount"] >= 0).all()
    assert (orders["discount"] <= orders["gmv"]).all()
    assert (orders["discount"] <= 75.0).all()
    assert (orders.loc[orders["promo_code"].isna(), "discount"] == 0).all()
    assert (orders.loc[orders["promo_code"].notna(), "discount"] > 0).all()
    # Check promo formula min(15% * gmv, 75)
    pr = orders[orders["promo_code"].notna()]
    exp_disc = (pr["gmv"] * 0.15).clip(upper=75.0).round(2)
    assert (pr["discount"] - exp_disc).abs().max() == 0.0
    # Date range: exactly 112 full days (16 weeks)
    assert str(orders["order_date_ist"].min().date()) == "2026-08-03"
    assert str(orders["order_date_ist"].max().date()) == "2026-11-22"
    assert orders["order_date_ist"].nunique() == 112


def test_referential_integrity_and_audit_log() -> None:
    orders = pd.read_parquet(PROC / "orders_clean.parquet")
    customers = pd.read_parquet(PROC / "customers_clean.parquet")
    stores = pd.read_parquet(PROC / "stores_clean.parquet")
    riders = pd.read_parquet(PROC / "riders_clean.parquet")
    exp = pd.read_parquet(PROC / "experiment_clean.parquet")
    assert orders["customer_id"].isin(customers["customer_id"]).all()
    assert orders["store_id"].isin(stores["store_id"]).all()
    assert orders["rider_id"].isin(riders["rider_id"]).all()
    assert orders["customer_id"].isin(exp["customer_id"]).all()
    assert (orders["order_date_ist"] >= orders["signup_date"]).all()

    # Check cleaning log row progression
    log = pd.read_csv(PROC / "phase1_cleaning_log.csv")
    assert len(log) == 7
    assert int(log.iloc[0]["rows_before"]) == 340_249
    assert int(log.iloc[-1]["rows_after"]) == len(orders)
    # Every step's rows_after equals next step's rows_before
    for i in range(len(log) - 1):
        assert int(log.iloc[i]["rows_after"]) == int(log.iloc[i + 1]["rows_before"])

    extra = json.loads((PROC / "phase1_extra_checks.json").read_text(encoding="utf-8"))
    assert extra["zero_order_store_nights"] == 0
    assert extra["city_mismatch_store"] == 0
    assert extra["city_mismatch_rider"] == 0
    assert extra["city_mismatch_customer"] == 0


def run_all() -> None:
    tests = [
        test_phase1_outputs_exist,
        test_order_uniqueness_and_no_test_or_refunds,
        test_city_and_timezone_standardization,
        test_night_rules_and_fee_integrity,
        test_refund_reconciliation,
        test_status_delivery_and_numeric_bounds,
        test_referential_integrity_and_audit_log,
    ]
    for t in tests:
        t()
        print(f"PASS: {t.__name__}")
    print(f"\nAll {len(tests)} Phase 1 assertion tests passed.")


if __name__ == "__main__":
    run_all()
