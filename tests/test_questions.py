"""Assertion tests for Phase 3 (all 12 DuckDB business questions)."""
from __future__ import annotations

import json
from pathlib import Path
import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"
RAW = ROOT / "data" / "raw"
SQL_DIR = ROOT / "sql"


def test_all_12_sql_files_exist_and_run() -> None:
    expected = [
        "q01_delivered_orders.sql",
        "q02_net_gmv_by_city.sql",
        "q03_night_share_pct.sql",
        "q04_aov_since_launch.sql",
        "q05_on_time_pct.sql",
        "q06_cm_per_order_since_launch.sql",
        "q07_worst_night_city.sql",
        "q08_night_repeat_rate.sql",
        "q09_refund_rate_since_launch.sql",
        "q10_duplicates_removed.sql",
        "q11_raw_utc_rows.sql",
        "q12_experiment_night_orders.sql",
    ]
    con = duckdb.connect()
    con.execute(f"CREATE VIEW orders_econ AS SELECT * FROM read_parquet('{(PROC / 'orders_with_economics.parquet').as_posix()}')")
    con.execute(f"CREATE VIEW experiment_clean AS SELECT * FROM read_parquet('{(PROC / 'experiment_clean.parquet').as_posix()}')")
    con.execute(f"CREATE VIEW orders_raw AS SELECT * FROM read_csv_auto('{(RAW / 'orders.csv').as_posix()}', all_varchar=TRUE, nullstr='__NO_NULL__')")
    for f in expected:
        p = SQL_DIR / f
        assert p.exists(), f"Missing SQL file: {f}"
        df = con.execute(p.read_text(encoding="utf-8")).df()
        assert len(df) >= 1, f"Empty result for {f}"


def test_cross_check_against_pandas() -> None:
    orders = pd.read_parquet(PROC / "orders_with_economics.parquet")
    raw = pd.read_csv(RAW / "orders.csv", dtype=str, keep_default_na=False)
    data = json.loads((PROC / "phase3_answers.json").read_text(encoding="utf-8"))
    t = data["tables"]

    deliv = orders[orders["is_delivered"]]
    deliv_post = deliv[deliv["is_post_launch"]]

    # Q1: All 16 weeks delivered orders
    assert t["q01"][0]["delivered_orders_all_16_weeks"] == len(deliv)
    # Q2: Net GMV by city since launch sums to delivered_post net_gmv
    q2_sum = sum(r["net_gmv_inr"] for r in t["q02"])
    assert abs(q2_sum - float(deliv_post["net_gmv_canon"].sum())) < 0.1
    # Q3: Night share % since launch
    exp_share = round(100.0 * deliv_post["is_night"].mean(), 2)
    assert abs(t["q03"][0]["night_share_pct"] - exp_share) < 0.01
    # Q6: Night CM post fixed since launch matches overall night (since night launched W9)
    q6_night = [r for r in t["q06"] if r["daypart"].startswith("Night")][0]
    assert abs(q6_night["cm_post_total_inr"] - float(orders.loc[orders["is_night"], "cm_post_night_cost"].sum())) < 0.1
    # Q7: Worst city is Hyderabad
    assert t["q07"][0]["city"] == "Hyderabad"
    # Q10: Raw duplicate rows removed = 1,133 + 2,569 = 3,702
    assert t["q10"][0]["total_duplicate_rows_removed"] == len(raw) - raw["order_id"].nunique()
    # Q11: Raw UTC rows (NOT deduplicated!)
    raw_utc = int(raw["created_at"].str.strip().str.endswith("Z").sum())
    assert t["q11"][0]["raw_utc_rows"] == raw_utc
    assert t["q11"][0]["raw_total_rows"] == len(raw)
    # Q12: Experiment night orders/assigned user (delivered only)
    q12_map = {r["experiment_group"]: r["night_orders_per_assigned_user"] for r in t["q12"]}
    assert q12_map["free_delivery"] > q12_map["control"]
    assert abs(t["q12"][0]["pct_lift_vs_control"] - 14.85) <= 0.05


def test_answers_csv_has_12_rows() -> None:
    df = pd.read_csv(PROC / "phase3_answers.csv")
    assert len(df) == 12
    assert list(df["q_num"]) == list(range(1, 13))
    assert df["answer"].notna().all()
    assert df["query_sql"].notna().all()


def run_all() -> None:
    tests = [
        test_all_12_sql_files_exist_and_run,
        test_cross_check_against_pandas,
        test_answers_csv_has_12_rows,
    ]
    for fn in tests:
        fn()
        print(f"PASS: {fn.__name__}")
    print(f"\nAll {len(tests)} Phase 3 tests passed.")


if __name__ == "__main__":
    run_all()
