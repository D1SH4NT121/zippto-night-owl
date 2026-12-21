"""Assertion tests for Phase 4 experiment readout & DiD analysis."""
from __future__ import annotations

import json
from pathlib import Path
import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"


def test_phase4_outputs_exist() -> None:
    expected = [
        "customer_experiment_panel.parquet",
        "phase4_balance.csv",
        "phase4_experiment_effects.csv",
        "phase4_city_subgroups.csv",
        "phase4_novelty_weekly.csv",
        "phase4_night_launch_did.csv",
        "phase4_night_launch_weekly.csv",
        "phase4_summary.json",
    ]
    for f in expected:
        assert (PROC / f).exists(), f"Missing Phase 4 output: {f}"


def test_customer_panel_includes_all_zero_order_customers() -> None:
    cust = pd.read_parquet(PROC / "customer_experiment_panel.parquet")
    exp = pd.read_parquet(PROC / "experiment_clean.parquet")
    orders = pd.read_parquet(PROC / "orders_with_economics.parquet")

    assert len(cust) == len(exp) == 42_000
    assert cust["customer_id"].is_unique
    assert (cust["post_all_deliv_orders"] == 0).sum() > 0
    assert (cust["post_night_deliv_orders"] == 0).sum() > 0

    # Totals reconcile exactly to orders_with_economics
    post = orders[orders["period"] == "post_launch"]
    assert int(cust["post_all_deliv_orders"].sum()) == int(post["is_delivered"].sum())
    assert abs(float(cust["post_all_cm_pre"].sum() - post["cm_pre_night_cost"].sum())) < 1e-4
    assert abs(float(cust["post_night_cm_pre"].sum() - post.loc[post["is_night"], "cm_pre_night_cost"].sum())) < 1e-4
    assert abs(float(cust["post_day_cm_pre"].sum() - post.loc[~post["is_night"], "cm_pre_night_cost"].sum())) < 1e-4

    # Both fixed-cost allocations sum to exactly Rs 2,060,800.00
    assert abs(float(cust["night_fixed_assigned_share"].sum()) - 2_060_800.0) < 0.05
    assert abs(float(cust["post_night_night_cost_ord_alloc"].sum()) - 2_060_800.0) < 0.05


def test_assigned_share_cancels_in_treatment_effect() -> None:
    eff = pd.read_csv(PROC / "phase4_experiment_effects.csv")
    pre = eff[(eff["segment"] == "Night (00-04)") & (eff["metric"] == "CM pre fixed / assigned cust (Rs)") & (eff["method"].str.startswith("Welch"))].iloc[0]
    post_a = eff[(eff["segment"] == "Night (00-04)") & (eff["metric"] == "CM post fixed [assigned share] / cust (Rs)") & (eff["method"].str.startswith("Welch"))].iloc[0]
    assert abs(float(pre["diff"]) - float(post_a["diff"])) < 1e-6


def test_duckdb_sql_matches_customer_panel() -> None:
    con = duckdb.connect()
    con.execute(f"CREATE VIEW customer_panel AS SELECT * FROM read_parquet('{(PROC / 'customer_experiment_panel.parquet').as_posix()}')")
    lines = [ln for ln in (ROOT / "sql" / "phase4_experiment.sql").read_text(encoding="utf-8").splitlines() if not ln.strip().startswith("--")]
    stmts = [s.strip() for s in "\n".join(lines).split(";") if s.strip()]
    srm_sql = con.execute(stmts[0]).df()
    assert int(srm_sql["assigned_customers"].sum()) == 42_000
    fc_sql = con.execute(stmts[2]).df()
    assert abs(float(fc_sql["fixed_cost_assigned_share"].sum()) - 2_060_800.0) < 0.05
    assert abs(float(fc_sql["fixed_cost_order_alloc"].sum()) - 2_060_800.0) < 0.05


def test_multiple_testing_and_did_sanity() -> None:
    eff = pd.read_csv(PROC / "phase4_experiment_effects.csv")
    adj = eff[eff["q_bh_fdr"].notna()]
    assert len(adj) > 0
    assert (adj["q_bh_fdr"] >= adj["p_raw"] - 1e-12).all()
    assert (adj["p_bonferroni"] >= adj["p_raw"] - 1e-12).all()

    did = pd.read_csv(PROC / "phase4_night_launch_did.csv")
    assert len(did) == 8
    # DiD identity: (treat_post - treat_pre) - (ctrl_post - ctrl_pre) == did_estimate
    for _, r in did.iterrows():
        check = (r["treat_post"] - r["treat_pre"]) - (r["ctrl_post"] - r["ctrl_pre"])
        assert abs(check - r["did_estimate"]) <= 0.05


def run_all() -> None:
    tests = [
        test_phase4_outputs_exist,
        test_customer_panel_includes_all_zero_order_customers,
        test_assigned_share_cancels_in_treatment_effect,
        test_duckdb_sql_matches_customer_panel,
        test_multiple_testing_and_did_sanity,
    ]
    for t in tests:
        t()
        print(f"PASS: {t.__name__}")
    print(f"\nAll {len(tests)} Phase 4 assertion tests passed.")


if __name__ == "__main__":
    run_all()
