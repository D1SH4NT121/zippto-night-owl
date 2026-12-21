"""Assertion tests for Phase 5 dashboard data, KPI matching vs reports, and empty selections."""
from __future__ import annotations

import json
import py_compile
import sys
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.dashboard_metrics import compute_kpis, filter_cube, filter_cust_repeat, fmt_inr

PROC = ROOT / "data" / "processed"
APP = ROOT / "data" / "app"


def test_app_data_exists_and_is_small() -> None:
    assert (APP / "cube_orders.parquet").exists()
    assert (APP / "cust_repeat_cube.parquet").exists()
    total_mb = sum(p.stat().st_size for p in APP.iterdir() if p.is_file()) / (1024 * 1024)
    assert total_mb < 5.0, f"data/app too large for fast cloud load: {total_mb:.2f} MB"
    print(f"  data/app total size = {total_mb:.2f} MB")


def test_unfiltered_dashboard_matches_reports() -> None:
    cube = pd.read_parquet(APP / "cube_orders.parquet")
    cust_s = pd.read_parquet(APP / "cust_repeat_cube.parquet")
    orders = pd.read_parquet(PROC / "orders_with_economics.parquet")
    p2 = json.loads((PROC / "phase2_summary.json").read_text(encoding="utf-8"))

    k = compute_kpis(cube, cust_s)
    assert k["delivered_orders"] == p2["gmv_totals_canonical"]["delivered_orders"]
    assert k["placed_orders"] == p2["gmv_totals_canonical"]["placed_orders"]
    assert abs(k["gross_gmv"] - p2["gmv_totals_canonical"]["gross_gmv_inr"]) <= 0.05
    assert abs(k["net_gmv"] - p2["gmv_totals_canonical"]["net_gmv_inr"]) <= 0.05
    assert abs(k["cm_pre_total"] - p2["headline_totals"]["overall_cm_pre_inr"]) <= 0.05
    assert abs(k["night_store_cost"] - p2["store_nights"]["total_night_store_cost_inr"]) <= 0.05
    assert abs(k["cm_post_total"] - p2["headline_totals"]["overall_cm_post_inr"]) <= 0.05

    # Exact repeat rate check against raw delivered orders
    deliv = orders[orders["is_delivered"]]
    pc = deliv.groupby("customer_id").size()
    exp_rr = round(float((pc >= 2).sum() / len(pc) * 100.0), 2)
    assert k["repeat_rate_pct"] == exp_rr, f"Repeat rate mismatch: {k['repeat_rate_pct']} vs {exp_rr}"

    # Exact on-time % check
    exp_ot = round(float(deliv["is_on_time"].mean() * 100.0), 2)
    assert k["on_time_pct"] == exp_ot, f"On-time % mismatch: {k['on_time_pct']} vs {exp_ot}"


def test_filtered_slices_match_orders() -> None:
    cube = pd.read_parquet(APP / "cube_orders.parquet")
    cust_s = pd.read_parquet(APP / "cust_repeat_cube.parquet")
    orders = pd.read_parquet(PROC / "orders_with_economics.parquet")

    # Slice 1: Night only, control only
    cf = filter_cube(cube, hour_bands=["Night (00-04)"], exp_groups=["control"])
    uf = filter_cust_repeat(cust_s, hour_bands=["Night (00-04)"], exp_groups=["control"])
    k = compute_kpis(cf, uf)
    raw_sub = orders[orders["is_night"] & (orders["experiment_group"] == "control")]
    raw_d = raw_sub[raw_sub["is_delivered"]]
    assert k["delivered_orders"] == len(raw_d)
    assert abs(k["gross_gmv"] - round(float(raw_d["gmv"].sum()), 2)) <= 0.05
    assert abs(k["cm_post_total"] - round(float(raw_sub["cm_post_night_cost"].sum()), 2)) <= 0.05
    pc = raw_d.groupby("customer_id").size()
    assert k["repeat_rate_pct"] == round(float((pc >= 2).sum() / len(pc) * 100.0), 2)

    # Slice 2: Empty selection (Night during Pre-Experiment W1-W8)
    cf_empty = filter_cube(cube, hour_bands=["Night (00-04)"], weeks=[1, 2, 3, 4])
    uf_empty = filter_cust_repeat(cust_s, hour_bands=["Night (00-04)"], weeks=[1, 2, 3, 4])
    k_empty = compute_kpis(cf_empty, uf_empty)
    assert k_empty["empty"] is True
    assert k_empty["delivered_orders"] == 0
    assert k_empty["gross_gmv"] == 0.0


def test_control_scaled_breakeven_copied_correctly() -> None:
    p2_be = pd.read_csv(PROC / "phase2_city_breakeven_control_scaled.csv")
    app_be = pd.read_csv(APP / "phase2_city_breakeven_control_scaled.csv")
    assert p2_be.equals(app_be)
    # Confirm Mumbai does NOT break even in either window
    mum = app_be[app_be["city"] == "Mumbai"]
    assert (~mum["breaks_even_at_rs25"]).all(), "Mumbai should NOT break even at Rs 25!"
    # Confirm Bengaluru breaks even in both windows
    blr = app_be[app_be["city"] == "Bengaluru"]
    assert (blr["breaks_even_at_rs25"]).all(), "Bengaluru should break even at Rs 25!"


def test_shared_pdf_and_app_source_files_identical() -> None:
    shared = [
        "phase1_cleaning_log.csv",
        "phase1_extra_checks.json",
        "phase2_by_day_night.csv",
        "phase2_sensitivity.csv",
        "phase2_breakeven.csv",
        "phase2_city_breakeven_control_scaled.csv",
        "phase2_by_city_hour_band.csv",
        "phase2_summary.json",
        "phase3_answers.csv",
        "phase4_balance.csv",
        "phase4_experiment_effects.csv",
        "phase4_novelty_weekly.csv",
        "phase4_night_launch_did.csv",
        "phase4_night_launch_weekly.csv",
        "phase4_summary.json",
        "phase6_city_sensitivity_rs25.csv",
        "phase6_hub_consolidation.csv",
        "phase6_city_breakeven_fee.csv",
    ]
    for fname in shared:
        assert (PROC / fname).read_bytes() == (APP / fname).read_bytes(), f"Drift detected in {fname}!"


def test_indian_currency_formatting_and_clean_copy() -> None:
    assert fmt_inr(179631206.20, 0) == "₹17,96,31,206"
    assert fmt_inr(-714893.05, 0) == "-₹7,14,893"
    assert fmt_inr(475.08, 2) == "₹475.08"
    assert fmt_inr(128800, 0) == "₹1,28,800"
    # Keep test_indian_currency_formatting_and_clean_copy working even though APP_DIR is used inside app/
    assert (APP / "night_waterfall.csv").exists()
    # Confirm waterfall sums match night CM pre and post exactly
    wf = pd.read_csv(APP / "night_waterfall.csv")
    p2_dn = pd.read_csv(APP / "phase2_by_day_night.csv")
    night_dn = p2_dn[p2_dn["day_or_night"].str.startswith("Night")].iloc[0]
    assert abs(float(wf.loc[wf["step"] == "Before store cost", "value"].iloc[0]) - float(night_dn["cm_pre_per_deliv"])) <= 0.02
    assert abs(float(wf.loc[wf["step"] == "Final margin", "value"].iloc[0]) - float(night_dn["cm_post_per_deliv"])) <= 0.02
    assert (ROOT / "app" / "styles.css").exists()
    assert (ROOT / "app" / "components.py").exists()
    src = (ROOT / "app" / "streamlit_app.py").read_text(encoding="utf-8")
    for banned in ["numbers cannot drift", "Pushback", "data/app", "🦉", "📋", "📈", "🔎", "💰", "🧪", "🧹"]:
        assert banned not in src, f"Found banned text/emoji in dashboard: {banned}"


def test_streamlit_app_compiles() -> None:
    py_compile.compile(str(ROOT / "app" / "components.py"), doraise=True)
    py_compile.compile(str(ROOT / "app" / "streamlit_app.py"), doraise=True)


def test_controls_and_persistence_in_app() -> None:
    """Interact with controls inside the live app and verify displayed numbers against raw orders."""
    import re
    from streamlit.testing.v1 import AppTest
    from app.components import fmt_inr_short
    from src.dashboard_metrics import fmt_indian_num

    # Check lakh/crore axis formatting (never k or M)
    assert fmt_inr_short(0) == "₹0"
    assert fmt_inr_short(250_000) == "₹2.5 L"
    assert fmt_inr_short(-1_000_000) == "-₹10 L"
    assert fmt_inr_short(10_000_000) == "₹1 Cr"
    for sample in [0, 50_000, 100_000, -200_000, 2_500_000, 10_000_000]:
        out = fmt_inr_short(sample)
        assert "k" not in out.lower() and "m" not in out.lower(), f"Bad axis label: {out}"

    # Confirm no leftover 'rent' word in app/streamlit_app.py or app/components.py
    for fname in ["streamlit_app.py", "components.py"]:
        txt = (ROOT / "app" / fname).read_text(encoding="utf-8")
        assert not re.search(r"\brent\b", txt, flags=re.IGNORECASE), f"Found 'rent' in {fname}"

    raw = pd.read_parquet(PROC / "orders_with_economics.parquet")
    # Derive week_num identically to src/build_app_data.py (W1 = 2026-08-03)
    raw["week_num"] = ((pd.to_datetime(raw["order_date_ist"]) - pd.Timestamp("2026-08-03")).dt.days // 7) + 1
    def _band(hr: int) -> str:
        if 0 <= hr < 4:
            return "Night (00-04)"
        if 6 <= hr < 11:
            return "Morning (06-11)"
        if 11 <= hr < 17:
            return "Midday (11-17)"
        if 17 <= hr < 22:
            return "Evening (17-22)"
        return "Late Evening (22-00)"
    raw["hour_band"] = raw["order_hour_ist"].map(_band)

    def _non_style_md(at) -> str:
        return "\n".join(x.value for x in at.markdown if not x.value.startswith("<style>"))

    def _scope_pill(at) -> str:
        hits = [x.value for x in at.markdown if "page-title-row" in x.value and not x.value.startswith("<style>")]
        return hits[0] if hits else ""

    # 1) Initial unfiltered Overview matches raw total
    at = AppTest.from_file(str(ROOT / "app" / "streamlit_app.py"), default_timeout=30).run()
    assert not at.exception
    raw_all_deliv = int(raw["is_delivered"].sum())
    assert fmt_indian_num(raw_all_deliv) in _non_style_md(at)

    # 2) Exact user combo: Gurugram + Hyderabad, Morning + Late Evening, W1-W12
    at.multiselect[0].select("Gurugram").select("Hyderabad")
    at.multiselect[1].select("Morning (06-11)").select("Late Evening (22-00)")
    at.slider[0].set_range(1, 12)
    at.run()
    assert not at.exception
    sub = raw[
        raw["city"].isin(["Gurugram", "Hyderabad"])
        & raw["hour_band"].isin(["Morning (06-11)", "Late Evening (22-00)"])
        & raw["week_num"].between(1, 12)
    ]
    sub_d = sub[sub["is_delivered"]]
    md = _non_style_md(at)
    pill = _scope_pill(at)
    assert "Gurugram, Hyderabad" in pill and "W1–W12" in pill and "Morning (06-11), Late Evening (22-00)" in pill
    assert fmt_indian_num(len(sub_d)) in md, f"Expected {fmt_indian_num(len(sub_d))} on Overview"
    assert fmt_indian_num(raw_all_deliv) not in md, "Unfiltered total should not remain on Overview!"
    assert fmt_inr(sub_d["gmv"].sum() / len(sub_d), 2) in md
    assert f"{sub_d['is_on_time'].mean() * 100.0:.2f}%" in md

    # 3) Add Night fee group filter and verify header pill + KPI update against raw
    at.multiselect[2].select("Paid night fee (₹25)").run()
    assert not at.exception
    sub_grp = sub[sub["experiment_group"] == "control"]
    sub_grp_d = sub_grp[sub_grp["is_delivered"]]
    assert "Paid night fee (₹25)" in _scope_pill(at)
    assert fmt_indian_num(len(sub_grp_d)) in _non_style_md(at)

    # 4) Navigate through all 4 fixed pages: filter row hidden + exact short note shown
    for hidden_page in ["Decision", "Economics", "Experiment", "Data & Questions"]:
        [b for b in at.button if b.label == hidden_page][0].click()
        at.run()
        assert not at.exception, f"Exception on {hidden_page}"
        assert len(at.multiselect) == 0, f"Multiselects should be hidden on {hidden_page}"
        assert len(at.slider) == 0, f"Slider should be hidden on {hidden_page}"
        assert "These results use a fixed period, so filters are on Overview and Drill-down." in _non_style_md(at)

    # Confirm no leftover 'store rent' in synced Q&A CSV
    assert "store rent" not in (APP / "phase3_answers.csv").read_text(encoding="utf-8").lower()
    assert "store rent" not in (PROC / "phase3_answers.csv").read_text(encoding="utf-8").lower()

    # 5) Switch Highlight week on Experiment from W8 -> W1
    [b for b in at.button if b.label == "Experiment"][0].click()
    at.run()
    assert at.selectbox[0].value == "W8"
    at.selectbox[0].select("W1").run()
    assert not at.exception
    assert at.selectbox[0].value == "W1"

    # 6) Navigate to Drill-down: verify filters active, only GUR & HYD city cards, store list updated
    [b for b in at.button if b.label == "Drill-down"][0].click()
    at.run()
    assert not at.exception
    assert all(not m.proto.disabled for m in at.multiselect)
    pill_dd = _scope_pill(at)
    assert "Gurugram, Hyderabad" in pill_dd and "W1–W12" in pill_dd and "Paid night fee (₹25)" in pill_dd
    city_btns = [b for b in at.button if "Night orders:" in b.label]
    assert len(city_btns) == 2
    assert any(b.label.startswith("Gurugram") for b in city_btns)
    assert any(b.label.startswith("Hyderabad") for b in city_btns)
    assert all(s == "All stores in Gurugram" or s.startswith("SGUR") for s in at.selectbox[0].options)

    # Click Hyderabad city card -> store dropdown switches to SHYD*
    [b for b in city_btns if b.label.startswith("Hyderabad")][0].click()
    at.run()
    assert not at.exception
    assert all(s == "All stores in Hyderabad" or s.startswith("SHYD") for s in at.selectbox[0].options)
    # Pick a single store SHYD00
    at.selectbox[0].select("SHYD00").run()
    assert not at.exception
    assert at.selectbox[0].value == "SHYD00"
    assert "Orders by hour · SHYD00" in _non_style_md(at)

    # 7) Navigate back to Overview via pill -> selections & filtered count still exact; Read Decision hides filters
    [b for b in at.button if b.label == "Overview"][0].click()
    at.run()
    assert not at.exception
    assert fmt_indian_num(len(sub_grp_d)) in _non_style_md(at)
    [b for b in at.button if b.label == "Read Decision"][0].click()
    at.run()
    assert not at.exception
    assert "<h1 class='page-title'>Decision</h1>" in _scope_pill(at)
    assert len(at.multiselect) == 0 and len(at.slider) == 0
    assert "These results use a fixed period, so filters are on Overview and Drill-down." in _non_style_md(at)
    # Returning to Overview keeps all saved filter values intact
    [b for b in at.button if b.label == "Overview"][0].click()
    at.run()
    assert at.multiselect[0].value == ["Gurugram", "Hyderabad"]
    assert at.multiselect[1].value == ["Morning (06-11)", "Late Evening (22-00)"]
    assert at.slider[0].value == (1, 12)
    assert at.multiselect[2].value == ["Paid night fee (₹25)"]


def run_all() -> None:
    tests = [
        test_app_data_exists_and_is_small,
        test_unfiltered_dashboard_matches_reports,
        test_filtered_slices_match_orders,
        test_control_scaled_breakeven_copied_correctly,
        test_shared_pdf_and_app_source_files_identical,
        test_indian_currency_formatting_and_clean_copy,
        test_streamlit_app_compiles,
        test_controls_and_persistence_in_app,
    ]
    for t in tests:
        t()
        print(f"PASS: {t.__name__}")
    print(f"\nAll {len(tests)} Phase 5 dashboard tests passed.")


if __name__ == "__main__":
    run_all()
