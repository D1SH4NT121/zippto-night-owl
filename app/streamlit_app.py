"""Zippto Night Owl — Executive Analytics Dashboard (Bento Fintech Edition).

Uses app/styles.css for the single stylesheet and app/components.py for reusable cards/charts.
All numbers come directly from the precomputed pipeline outputs without changing any calculation.
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.components import (
    BLUE_A,
    BLUE_B,
    GREEN,
    LOSS_RED,
    PINK,
    apply_indian_rupee_ticks,
    brand_lockup,
    card_header,
    city_gauge_card,
    city_progress_card,
    city_status_meta,
    clean_html_table,
    fee_test_trend_chart,
    hour_dot_chart,
    insight_card_html,
    load_css,
    night_waterfall_chart,
    note_rows_card,
    page_header,
    pink_stepped_lift_chart,
    small_kpi_card,
    soft_orders_table,
)
from app.extra_pages import render_ai_analyst, render_customers, render_forecast, render_simulator
from src.accounting import SCENARIO_META, fmt_pvalue
from src.dashboard_metrics import compute_kpis, filter_cube, filter_cust_repeat, fmt_indian_num, fmt_inr
from src.recommendations import generate_recommendations
from src.simulator import load_city_baselines

APP_DIR = ROOT / "data" / "app"
PAGES = [
    "Overview", "Decision", "Drill-down", "Economics", "Experiment",
    "Customers", "Forecast", "Simulator", "Ask the Data", "Data & Questions",
]
BAND_ORDER = [
    "Night (00-04)",
    "Morning (06-11)",
    "Midday (11-17)",
    "Evening (17-22)",
    "Late Evening (22-00)",
]

st.set_page_config(
    page_title="Zippto Night Owl",
    layout="wide",
    initial_sidebar_state="collapsed",
)


@st.cache_data(show_spinner=False)
def load_data() -> dict:
    return {
        "cube": pd.read_parquet(APP_DIR / "cube_orders.parquet"),
        "cust_slice": pd.read_parquet(APP_DIR / "cust_repeat_cube.parquet"),
        "waterfall": pd.read_csv(APP_DIR / "night_waterfall.csv"),
        "p1_log": pd.read_csv(APP_DIR / "phase1_cleaning_log.csv"),
        "p1_extra": json.loads((APP_DIR / "phase1_extra_checks.json").read_text(encoding="utf-8")),
        "p2_dn": pd.read_csv(APP_DIR / "phase2_by_day_night.csv"),
        "sens": pd.read_csv(APP_DIR / "phase2_sensitivity.csv"),
        "be_fee": pd.read_csv(APP_DIR / "phase2_breakeven.csv"),
        "be_city_ctrl": pd.read_csv(APP_DIR / "phase2_city_breakeven_control_scaled.csv"),
        "city_band": pd.read_csv(APP_DIR / "phase2_by_city_hour_band.csv"),
        "p3_ans": pd.read_csv(APP_DIR / "phase3_answers.csv"),
        "balance": pd.read_csv(APP_DIR / "phase4_balance.csv"),
        "exp_eff": pd.read_csv(APP_DIR / "phase4_experiment_effects.csv"),
        "novelty": pd.read_csv(APP_DIR / "phase4_novelty_weekly.csv"),
        "did": pd.read_csv(APP_DIR / "phase4_night_launch_did.csv"),
        "did_wk": pd.read_csv(APP_DIR / "phase4_night_launch_weekly.csv"),
        "p2_sum": json.loads((APP_DIR / "phase2_summary.json").read_text(encoding="utf-8")),
        "p4_sum": json.loads((APP_DIR / "phase4_summary.json").read_text(encoding="utf-8")),
        "p6_sens_c": pd.read_csv(APP_DIR / "phase6_city_sensitivity_rs25.csv"),
        "p6_hub": pd.read_csv(APP_DIR / "phase6_hub_consolidation.csv"),
        "p6_fee_c": pd.read_csv(APP_DIR / "phase6_city_breakeven_fee.csv"),
        # Phase 2b: accounting scenarios & store-night fact
        "p2_scen": pd.read_csv(APP_DIR / "phase2_accounting_scenarios.csv"),
        "p2_q67": pd.read_csv(APP_DIR / "phase2_q6_q7_by_scenario.csv"),
        "sn_fact": pd.read_parquet(APP_DIR / "store_night_fact.parquet"),
        # Phase 4b: guardrails, exploratory city RCT, MDE, DiD event study
        "p4_guard": pd.read_csv(APP_DIR / "phase4_guardrails.csv"),
        "p4_city_eff": pd.read_csv(APP_DIR / "phase4_exploratory_city_effects.csv"),
        "p4_mde": pd.read_csv(APP_DIR / "phase4_mde.csv"),
        "p4_event": pd.read_csv(APP_DIR / "phase4_did_event_study.csv"),
        # Bonus 1: customer intelligence & cohorts
        "b1_funnel": pd.read_csv(APP_DIR / "bonus1_adoption_funnel.csv"),
        "b1_freq": pd.read_csv(APP_DIR / "bonus1_night_freq_dist.csv"),
        "b1_cohorts": pd.read_csv(APP_DIR / "bonus1_cohorts.csv"),
        "b1_cross": pd.read_csv(APP_DIR / "bonus1_cross_daypart.csv"),
        "b1_csum": pd.read_csv(APP_DIR / "bonus1_customer_summary.csv"),
        "b1_sum": json.loads((APP_DIR / "bonus1_summary.json").read_text(encoding="utf-8")),
        # Bonus 2: 4-week demand forecast
        "b2_comp": pd.read_csv(APP_DIR / "bonus2_model_comparison.csv"),
        "b2_hf": pd.read_csv(APP_DIR / "bonus2_history_and_forecast.csv"),
        "b2_sum_df": pd.read_csv(APP_DIR / "bonus2_forecast_summary.csv"),
        "b2_meta": json.loads((APP_DIR / "bonus2_summary.json").read_text(encoding="utf-8")),
        # Bonus 3: AI evaluation scorecard
        "b3_eval": pd.read_csv(APP_DIR / "bonus3_ai_eval.csv"),
        "b3_meta": json.loads((APP_DIR / "bonus3_ai_eval_summary.json").read_text(encoding="utf-8")),
        # Simulator city baselines (lightweight precomputed dict from store_night_fact/orders)
        "sim_baselines": (
            load_city_baselines(pd.read_parquet(ROOT / "data" / "processed" / "orders_with_economics.parquet"))
            if (ROOT / "data" / "processed" / "orders_with_economics.parquet").exists()
            else _fallback_sim_baselines(pd.read_parquet(APP_DIR / "store_night_fact.parquet"), pd.read_parquet(APP_DIR / "cube_orders.parquet"))
        ),
    }


def _fallback_sim_baselines(sn_fact: pd.DataFrame, cube: pd.DataFrame) -> dict[str, dict[str, float]]:
    """Derive exact city simulator baselines purely from committed app files (for Streamlit Cloud)."""
    out: dict[str, dict[str, float]] = {}
    night_c = cube[(cube["hour_band"] == "Night (00-04)") & (cube["week_num"] >= 9)]
    for label in ["ALL 4 CITIES"] + sorted(sn_fact["city"].unique().tolist()):
        sn_s = sn_fact if label == "ALL 4 CITIES" else sn_fact[sn_fact["city"] == label]
        cb_s = night_c if label == "ALL 4 CITIES" else night_c[night_c["city"] == label]
        n_d = float(sn_s["delivered_orders"].sum())
        n_c = float(sn_s["cancelled_orders"].sum())
        n_stores = float(sn_s["store_id"].nunique())
        out[label] = {
            "n_stores": n_stores,
            "delivered_orders": n_d,
            "avg_gmv": float(sn_s["gross_gmv"].sum()) / n_d if n_d > 0 else 0.0,
            "avg_discount": float(sn_s["discount_delivered"].sum()) / n_d if n_d > 0 else 0.0,
            "avg_refund_abs": float(sn_s["refund_gmv"].abs().sum()) / n_d if n_d > 0 else 0.0,
            "avg_fee_observed": float(cb_s["delivery_fee_rev"].sum()) / n_d if n_d > 0 else 0.0,
            "obs_deliv_per_sn": n_d / (n_stores * 56.0) if n_stores > 0 else 0.0,
            "cancel_ratio_per_deliv": n_c / n_d if n_d > 0 else 0.0,
        }
    return out


def compute_refund_rates(cube: pd.DataFrame) -> dict[str, dict[str, float]]:
    """Exact post-launch refund rates by order count and by GMV value (matching Question 9)."""
    post = cube[cube["week_num"] >= 9]
    out = {}
    for label, mask in [("night", post["hour_band"] == "Night (00-04)"), ("day", post["hour_band"] != "Night (00-04)")]:
        sub = post[mask]
        deliv = int(sub["delivered_orders"].sum())
        ref_n = int(sub["refunded_orders"].sum())
        gross = float(sub["gross_gmv"].sum())
        net = float(sub["net_gmv"].sum())
        out[label] = {
            "count_pct": (ref_n / deliv * 100.0) if deliv else 0.0,
            "value_pct": ((gross - net) / gross * 100.0) if gross else 0.0,
        }
    return out


def _plain_scenario(raw: str) -> str:
    return {
        "Primary: cancelled=0 cost, refund=22% margin loss": "Primary rule (cancelled ₹0 cost; 22% margin lost on refund)",
        "Sens 1: cancelled incurs rider + packaging": "If cancelled orders still incur rider & packaging costs",
        "Sens 2: full refund amount lost (100% of refund)": "If full refund amount is lost (instead of only 22% margin)",
        "Sens 1+2: cancelled incurs cost + full refund lost": "Both combined (cancelled cost + full refund lost)",
        "Ref: refund 22% with pro-rata discount": "Reference: refund with proportional discount share",
        "Ref: ignore refunds completely": "Reference: ignoring refunds completely",
    }.get(raw, raw)


def _indianize_rupees(txt: str) -> str:
    """Format ₹ amounts inside prose strings using Indian lakh/crore grouping (display only)."""
    def _repl(m):
        sign = m.group(1) or ""
        raw_n = m.group(2).replace(",", "")
        dec = 2 if "." in raw_n else 0
        return fmt_inr(float(sign + raw_n), dec)
    txt = re.sub(r"(-?)₹([\d,]+\.?\d*)", _repl, str(txt))
    txt = re.sub(r"₹(-?)([\d,]+\.?\d*)", lambda m: fmt_inr(float((m.group(1) or "") + m.group(2).replace(",", "")), 2 if "." in m.group(2) else 0), txt)
    return txt


def _styled_plotly(fig: go.Figure, height: int = 290) -> go.Figure:
    fig.update_layout(
        height=height,
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
        font=dict(family="Geist, Inter, sans-serif", color="#0F172A", size=11.5),
        margin=dict(l=10, r=10, t=34, b=26),
        hoverlabel=dict(bgcolor="#FFFFFF", bordercolor="rgba(15,23,42,0.12)", font=dict(color="#0F172A", size=12)),
    )
    fig.update_xaxes(fixedrange=True)
    fig.update_yaxes(fixedrange=True)
    return fig


def _render_top_nav() -> str:
    if "active_page" not in st.session_state:
        st.session_state["active_page"] = "Overview"
    active = st.session_state["active_page"]

    # Brand + pill navigation on one crisp horizontal row (10 compact pills)
    nav_cols = st.columns([1.85, 0.78, 0.76, 0.84, 0.84, 0.84, 0.84, 0.74, 0.78, 0.94, 1.15])
    nav_cols[0].markdown(brand_lockup(), unsafe_allow_html=True)
    for idx, page in enumerate(PAGES):
        slug = page.lower().replace(" ", "_").replace("&", "and").replace("-", "_")
        is_sel = page == active
        key = f"nav_active_{slug}" if is_sel else f"nav_{slug}"
        if nav_cols[idx + 1].button(page, key=key, width="stretch"):
            st.session_state["active_page"] = page
            st.rerun()
    return st.session_state["active_page"]


def _save_filter_state() -> None:
    """Persist active filter selections in backing session_state keys across pages where filters are hidden."""
    if "flt_cities" in st.session_state:
        st.session_state["saved_cities"] = list(st.session_state["flt_cities"])
    if "flt_bands" in st.session_state:
        st.session_state["saved_bands"] = list(st.session_state["flt_bands"])
    if "flt_weeks" in st.session_state:
        st.session_state["saved_weeks"] = tuple(st.session_state["flt_weeks"])
    if "flt_groups" in st.session_state:
        st.session_state["saved_groups"] = list(st.session_state["flt_groups"])


def _render_filter_bar(cube: pd.DataFrame, active_page: str) -> tuple[list[str] | None, list[str] | None, list[int], list[str] | None, str]:
    all_cities = sorted(cube["city"].unique().tolist())
    all_bands = [b for b in BAND_ORDER if b in cube["hour_band"].unique()]
    group_map = {"Paid night fee (₹25)": "control", "Free night delivery (₹0)": "free_delivery"}
    hide_filters = active_page in (
        "Decision", "Economics", "Experiment", "Data & Questions",
        "Customers", "Forecast", "Simulator", "Ask the Data",
    )
    filters_enabled = not hide_filters

    # Backing session_state keys survive unmounting on fixed pages
    st.session_state.setdefault("saved_cities", [])
    st.session_state.setdefault("saved_bands", [])
    st.session_state.setdefault("saved_weeks", (1, 16))
    st.session_state.setdefault("saved_groups", [])

    if hide_filters:
        _save_filter_state()
        st.markdown(
            "<div class='num-label' style='margin:2px 2px 6px 2px;'>"
            "These results use a fixed period, so filters are on Overview and Drill-down."
            "</div>",
            unsafe_allow_html=True,
        )
        sel_cities = list(st.session_state["saved_cities"])
        sel_bands = list(st.session_state["saved_bands"])
        wk_lo, wk_hi = tuple(st.session_state["saved_weeks"])
        sel_grp_lbls = list(st.session_state["saved_groups"])
    else:
        # Restore widget keys from backing keys whenever returning from a page with hidden filters
        if "flt_cities" not in st.session_state:
            st.session_state["flt_cities"] = list(st.session_state["saved_cities"])
        if "flt_bands" not in st.session_state:
            st.session_state["flt_bands"] = list(st.session_state["saved_bands"])
        if "flt_weeks" not in st.session_state:
            st.session_state["flt_weeks"] = tuple(st.session_state["saved_weeks"])
        if "flt_groups" not in st.session_state:
            st.session_state["flt_groups"] = list(st.session_state["saved_groups"])

        fc = st.columns([1.2, 1.35, 1.85, 1.4])
        with fc[0]:
            st.markdown("<div class='filter-label'>City</div>", unsafe_allow_html=True)
            sel_cities = st.multiselect(
                "City", all_cities, key="flt_cities", placeholder="All cities",
                label_visibility="collapsed", disabled=not filters_enabled, on_change=_save_filter_state,
            )
        with fc[1]:
            st.markdown("<div class='filter-label'>Hour band (IST)</div>", unsafe_allow_html=True)
            sel_bands = st.multiselect(
                "Hour band", all_bands, key="flt_bands", placeholder="All hour bands",
                label_visibility="collapsed", disabled=not filters_enabled, on_change=_save_filter_state,
            )
        with fc[2]:
            st.markdown("<div class='filter-label'>Week range (W1–W8 pre-launch, W9–W16 post)</div>", unsafe_allow_html=True)
            wk_lo, wk_hi = st.slider(
                "Week range", min_value=1, max_value=16, key="flt_weeks", format="W%d",
                label_visibility="collapsed", disabled=not filters_enabled, on_change=_save_filter_state,
            )
        with fc[3]:
            st.markdown("<div class='filter-label'>Night fee group</div>", unsafe_allow_html=True)
            sel_grp_lbls = st.multiselect(
                "Night fee group", list(group_map.keys()), key="flt_groups", placeholder="All groups",
                label_visibility="collapsed", disabled=not filters_enabled, on_change=_save_filter_state,
            )

        # Quick scope presets + one-click reset via on_click callbacks
        # (runs BEFORE widgets are instantiated on rerun — prevents StreamlitAPIException!)
        def _apply_preset(cities: list[str], bands: list[str], weeks: tuple[int, int], groups: list[str]) -> None:
            st.session_state["flt_cities"] = list(cities)
            st.session_state["flt_bands"] = list(bands)
            st.session_state["flt_weeks"] = tuple(weeks)
            st.session_state["flt_groups"] = list(groups)
            _save_filter_state()

        pc = st.columns([1.05, 1.15, 1.05, 0.95, 4.0])
        pc[0].button("Night since launch", key="preset_night_post", width="stretch", on_click=_apply_preset, args=([], ["Night (00-04)"], (9, 16), []))
        pc[1].button("All post-launch", key="preset_all_post", width="stretch", on_click=_apply_preset, args=([], [], (9, 16), []))
        pc[2].button("Full 16 weeks", key="preset_full_16", width="stretch", on_click=_apply_preset, args=([], [], (1, 16), []))
        pc[3].button("Reset filters", key="preset_reset", width="stretch", on_click=_apply_preset, args=([], [], (1, 16), []))

    eff_cities = sel_cities if sel_cities else None
    eff_bands = sel_bands if sel_bands else None
    eff_weeks = list(range(wk_lo, wk_hi + 1))
    eff_groups = [group_map[x] for x in sel_grp_lbls] if sel_grp_lbls else None

    scope_parts = [
        ", ".join(sel_cities) if sel_cities else "All cities",
        f"W{wk_lo}–W{wk_hi}",
        ", ".join(sel_bands) if sel_bands else "All hours",
    ]
    if sel_grp_lbls:
        scope_parts.append(", ".join(sel_grp_lbls))
    return eff_cities, eff_bands, eff_weeks, eff_groups, "  ·  ".join(scope_parts)


def _empty_state() -> None:
    st.markdown(
        "<div class='b-card' style='text-align:center;padding:42px 24px;'>"
        "<h3 class='b-card-title' style='margin-bottom:8px;'>No delivered orders match these filters</h3>"
        "<div class='num-label'>Night delivery (00:00–04:00 IST) launched on 28 Sep 2026 (Week 9), so Weeks 1–8 have zero night orders. "
        "Widen the week range or clear a filter above to see results.</div>"
        "</div>",
        unsafe_allow_html=True,
    )


def render_overview(data: dict, cube_f: pd.DataFrame, cust_f: pd.DataFrame, kpis: dict, scope_label: str) -> None:
    page_header("Overview", scope_label)
    if kpis["empty"]:
        _empty_state()
        return

    # Executive Night-Since-Launch strip (Fixed: W9–W16 / Exp W1–W8; clearly separated from Filtered cards below!)
    night_dn = data["p2_dn"].loc[data["p2_dn"]["day_or_night"].str.startswith("Night")].iloc[0]
    post_cube = data["cube"][data["cube"]["week_num"] >= 9]
    post_all_d = int(post_cube["delivered_orders"].sum())
    post_night_d = int(night_dn["delivered_orders"])
    night_share_pct = (post_night_d / post_all_d * 100.0) if post_all_d > 0 else 0.0
    post_night_ot = float(post_cube[post_cube["hour_band"] == "Night (00-04)"]["on_time_orders"].sum()) / post_night_d * 100.0 if post_night_d > 0 else 0.0
    q8_txt = str(data["p3_ans"].loc[data["p3_ans"]["q_num"] == 8, "answer"].iloc[0])
    q8_pct = q8_txt.split("%")[0].strip() + "%" if "%" in q8_txt else "—"

    st.markdown(
        "<div class='num-label' style='margin:0 2px 6px 2px;'><strong>Executive night snapshot</strong> — "
        "<strong>Fixed: since launch</strong> (Dataset W9–W16 · Exp W1–W8 · 28 Sep – 22 Nov 2026 IST). Cards marked <em>Filtered</em> below respond to the controls above.</div>",
        unsafe_allow_html=True,
    )
    with st.container(key="ov_night_strip"):
        nk = st.columns(6, gap="small")
        with nk[0]:
            small_kpi_card("Night orders", fmt_indian_num(post_night_d), "Delivered 00–04 IST", badge="Fixed")
        with nk[1]:
            small_kpi_card("Night share", f"{night_share_pct:.2f}%", "Of post-launch orders", badge="Fixed")
        with nk[2]:
            small_kpi_card("Night CM / ord", fmt_inr(night_dn["cm_post_per_deliv"], 2), f"Pre-cost {fmt_inr(night_dn['cm_pre_per_deliv'], 2)}", badge="Fixed", value_class="num-loss" if float(night_dn["cm_post_per_deliv"]) < 0 else "")
        with nk[3]:
            small_kpi_card("Total night CM", fmt_inr(night_dn["cm_post_total"], 0), f"After {fmt_inr(night_dn['night_store_cost'], 0)} cost", badge="Fixed", value_class="num-loss" if float(night_dn["cm_post_total"]) < 0 else "")
        with nk[4]:
            small_kpi_card("Night repeat", q8_pct, "2+ night orders (Q8)", badge="Fixed")
        with nk[5]:
            small_kpi_card("Night on-time", f"{post_night_ot:.2f}%", "Promised: 15 min", badge="Fixed")
    st.markdown("<div style='height:10px;'></div>", unsafe_allow_html=True)

    # ROW 1: Large striped-blue waterfall (left 8 cols) + Gross GMV with striped city bars (right 4 cols)
    r1_l, r1_r = st.columns([1.85, 1.0], gap="medium")
    with r1_l:
        with st.container(border=True):
            card_header("Night margin per order", badge="Fixed: since launch")
            wf_fig = night_waterfall_chart(data["waterfall"])
            st.plotly_chart(wf_fig, width="stretch", config={"displayModeBar": False})
            st.markdown(
                "<div class='num-label'>Fixed: uses all post-launch night orders (00:00–04:00 IST, 28 Sep – 22 Nov 2026) to show full unit economics. Hover any bar for running total.</div>",
                unsafe_allow_html=True,
            )
    with r1_r:
        city_totals = cube_f.groupby("city", observed=True)["gross_gmv"].sum().reset_index()
        city_progress_card(kpis["gross_gmv"], kpis["net_gmv"], city_totals)

    # ROW 2: Pink stepped lift chart + Delivered orders dot chart + Gradient insight card
    r2_a, r2_b, r2_c = st.columns([1.05, 1.15, 1.0], gap="medium")
    with r2_a:
        with st.container(border=True):
            card_header("Free-delivery night lift", badge="Fixed: since launch")
            st.plotly_chart(pink_stepped_lift_chart(data["novelty"]), width="stretch", config={"displayModeBar": False})
            st.markdown(
                "<div class='num-label'>Fixed: randomised test result across all 42,000 assigned users (W1–W8 lift faded to 0% by Week 8).</div>",
                unsafe_allow_html=True,
            )

    with r2_b:
        with st.container(border=True):
            hourly = cube_f.groupby("order_hour_ist", observed=True)["delivered_orders"].sum().reset_index()
            dot_fig, peak_lbl = hour_dot_chart(hourly)
            card_header("Delivered orders", badge=f"Peak: {peak_lbl}")
            st.markdown(
                f"<div class='med-num' style='margin:0 0 2px 0;'>{fmt_indian_num(kpis['delivered_orders'])}</div>"
                f"<div class='num-label' style='margin-bottom:4px;'>By IST hour · Filtered · Cancelled: {kpis['cancel_rate_pct']:.2f}%</div>",
                unsafe_allow_html=True,
            )
            st.plotly_chart(dot_fig, width="stretch", config={"displayModeBar": False})

    with r2_c:
        night_cm_post = float(data["p2_dn"].loc[data["p2_dn"]["day_or_night"].str.startswith("Night"), "cm_post_per_deliv"].iloc[0])
        night_cm_pre = float(data["p2_dn"].loc[data["p2_dn"]["day_or_night"].str.startswith("Night"), "cm_pre_per_deliv"].iloc[0])
        night_rent = float(data["p2_dn"].loc[data["p2_dn"]["day_or_night"].str.startswith("Night"), "night_cost_per_deliv"].iloc[0])
        st.markdown(
            insight_card_html(
                fmt_inr(night_cm_post, 2),
                "per night order  ·  Fixed: all post-launch night orders",
                f"Night earns +{fmt_inr(night_cm_pre, 2)} before store cost, then {fmt_inr(night_rent, 2)} of fixed store cost pushes it into a loss.",
            ),
            unsafe_allow_html=True,
        )
        st.markdown("<div style='height:8px;'></div>", unsafe_allow_html=True)
        if st.button("Read Decision", key="cta_decision", width="stretch"):
            st.session_state["active_page"] = "Decision"
            st.rerun()

    # ROW 3: 4 balanced small KPI cards (all follow filters!)
    r3 = st.columns(4, gap="medium")
    with r3[0]:
        small_kpi_card("Repeat rate", f"{kpis['repeat_rate_pct']:.2f}%", f"{fmt_indian_num(kpis['repeat_customers'])} of {fmt_indian_num(kpis['active_customers'])} active customers", badge="Filtered")
    with r3[1]:
        small_kpi_card("AOV", fmt_inr(kpis["aov_gross"], 2), "Gross GMV per delivered order", badge="Filtered")
    with r3[2]:
        m_cls = "num-loss" if kpis["cm_post_per_deliv"] < 0 else ""
        small_kpi_card("Margin per order", fmt_inr(kpis["cm_post_per_deliv"], 2), f"After store cost · Pre-cost {fmt_inr(kpis['cm_pre_per_deliv'], 2)}", badge="Filtered", value_class=m_cls)
    with r3[3]:
        small_kpi_card("On-time %", f"{kpis['on_time_pct']:.2f}%", "Promised: 10 min day / 15 min night", badge="Filtered")


def render_decision(data: dict, ref_rates: dict) -> None:
    page_header("Decision", "Fixed: since launch (28 Sep – 22 Nov 2026)")

    # Three short decision lines
    lines = [
        ("1", "<strong>End free night delivery immediately</strong> and charge ₹25 (consider testing ₹29–₹35 where feasible)."),
        ("2", "<strong>Keep night delivery in Bengaluru</strong> (monitor refund loss — it turns negative if the full refund is lost); run a <strong>4-week trial in Mumbai</strong> targeting <strong>38+ delivered orders/store-night</strong>."),
        ("3", "<strong>Pause Gurugram and Hyderabad</strong> unless a 1–2 hub store pilot proves 15-minute delivery and 85–100% order retention."),
    ]
    for num, txt in lines:
        st.markdown(f"<div class='decision-line'><span class='decision-num'>{num}</span><span>{txt}</span></div>", unsafe_allow_html=True)
    st.markdown(
        "<div class='num-label' style='margin:4px 2px 16px 2px;'>Only the fee waiver was tested in a randomised experiment. "
        "The city-by-city plan is based on observed demand projected at ₹25, not separate city experiments.</div>",
        unsafe_allow_html=True,
    )

    # Three evidence cards (headline number + one chart each)
    night_dn = data["p2_dn"][data["p2_dn"]["day_or_night"].str.startswith("Night")].iloc[0]
    eff = data["exp_eff"]
    night_cm_adj = eff[(eff["segment"] == "Night (00-04)") & (eff["metric"] == "CM pre fixed / assigned cust (Rs)") & (eff["method"].str.startswith("CUPED"))].iloc[0]
    ss = data["be_city_ctrl"][data["be_city_ctrl"]["window"].str.startswith("Steady")].set_index("city")
    ss_cities = ss.drop(index="ALL 4 CITIES").sort_values("scaled_deliv_per_store_night", ascending=False)

    ec = st.columns(3, gap="medium")
    with ec[0]:
        with st.container(border=True):
            card_header("Night loss after store cost", badge="Fixed: since launch")
            st.markdown(f"<div class='med-num num-loss'>{fmt_inr(night_dn['cm_post_total'], 0)}</div>", unsafe_allow_html=True)
            st.markdown(f"<div class='num-label' style='min-height:36px;'>+{fmt_inr(night_dn['cm_pre_per_deliv'], 2)}/order before store cost; {fmt_inr(night_dn['cm_post_per_deliv'], 2)}/order after ₹20,60,800 store cost.</div>", unsafe_allow_html=True)
            fig = go.Figure(go.Bar(
                x=["Before store cost", "After store cost"],
                y=[float(night_dn["cm_pre_per_deliv"]), float(night_dn["cm_post_per_deliv"])],
                marker_color=[BLUE_A, LOSS_RED],
                text=[fmt_inr(night_dn["cm_pre_per_deliv"], 1), fmt_inr(night_dn["cm_post_per_deliv"], 1)],
                textposition="outside",
            ))
            fig.add_hline(y=0, line_color="#94A3B8", line_width=1)
            fig.update_layout(yaxis_range=[-42, 66], yaxis_tickprefix="₹")
            st.plotly_chart(_styled_plotly(fig, height=220), width="stretch", config={"displayModeBar": False})

    with ec[1]:
        nov_df = data["novelty"]
        w1_lift = float(nov_df.iloc[0]["night_orders_rel_pct"])
        w_last = nov_df.iloc[-1]
        w_last_wk = int(w_last["exp_week"])
        w_last_lift = float(w_last["night_orders_rel_pct"])
        with st.container(border=True):
            card_header("Free-delivery night impact", badge="Fixed: since launch")
            st.markdown(f"<div class='med-num num-loss'>{fmt_inr(night_cm_adj['diff'], 2)} / user</div>", unsafe_allow_html=True)
            st.markdown(f"<div class='num-label' style='min-height:36px;'>Order lift dropped from {w1_lift:+.1f}% in Week 1 to {w_last_lift:+.2f}% in Week {w_last_wk} — near-zero extra orders by Week {w_last_wk}.</div>", unsafe_allow_html=True)
            st.plotly_chart(pink_stepped_lift_chart(nov_df, height=220), width="stretch", config={"displayModeBar": False})

    with ec[2]:
        n_be_cities = int(ss_cities["breaks_even_at_rs25"].sum())
        with st.container(border=True):
            card_header("Cities breaking even at ₹25", badge="Weeks 5–8")
            st.markdown(f"<div class='med-num'>{n_be_cities} of {len(ss_cities)} cities</div>", unsafe_allow_html=True)
            st.markdown("<div class='num-label' style='min-height:36px;'>Bengaluru clears break-even; keeping it depends on refund loss (turns negative if full refund is lost).</div>", unsafe_allow_html=True)
            fig = go.Figure()
            fig.add_trace(go.Bar(name="Projected", x=ss_cities.index.tolist(), y=ss_cities["scaled_deliv_per_store_night"], marker_color=[GREEN if b else LOSS_RED for b in ss_cities["breaks_even_at_rs25"]]))
            fig.add_trace(go.Bar(name="Break-even", x=ss_cities.index.tolist(), y=ss_cities["breakeven_deliv_per_store_night"], marker_color=BLUE_B))
            fig.update_layout(barmode="group", yaxis_range=[0, 52], legend=dict(orientation="h", y=1.08, x=0.5, xanchor="center"))
            st.plotly_chart(_styled_plotly(fig, height=220), width="stretch", config={"displayModeBar": False})

    # Four 'Engine Load'-style city gauges (Projected, Exp W5-W8, fixed) with direct link to Drill-down
    gc = st.columns(4, gap="medium")
    for idx, city in enumerate(["Bengaluru", "Mumbai", "Hyderabad", "Gurugram"]):
        r = ss.loc[city]
        with gc[idx]:
            city_gauge_card(
                city,
                projected=float(r["scaled_deliv_per_store_night"]),
                breakeven=float(r["breakeven_deliv_per_store_night"]),
                scale_max=50.0,
            )
            if st.button(f"Inspect {city}", key=f"dec_to_dd_{city.lower()}", width="stretch"):
                st.session_state["drill_city"] = city
                st.session_state["active_page"] = "Drill-down"
                st.rerun()

    # City Snapshot table styled like 'Orders' with soft rows + same status pills (all columns kept)
    p6_sens_c = data["p6_sens_c"]
    p6_fee_c = data["p6_fee_c"]
    snap_rows = []
    for city in ["Bengaluru", "Mumbai", "Hyderabad", "Gurugram"]:
        r = ss.loc[city]
        s2_prof = float(p6_sens_c[(p6_sens_c["city"] == city) & (p6_sens_c["scenario"].str.startswith("Sens 2"))]["profit_4wk_inr"].iloc[0])
        be_f = float(p6_fee_c.loc[p6_fee_c["city"] == city, "breakeven_fee_inr"].iloc[0])
        prof_val = float(r["projected_cm_post_total_inr"])
        pill_txt, pill_cls = city_status_meta(city)
        snap_rows.append([
            city,
            f"{float(r['scaled_deliv_per_store_night']):.2f}",
            f"{float(r['breakeven_deliv_per_store_night']):.1f}",
            (f"{float(r['gap_vs_breakeven_per_sn']):+.2f}", "gain" if float(r["gap_vs_breakeven_per_sn"]) >= 0 else "loss"),
            (fmt_inr(prof_val), "gain" if prof_val >= 0 else "loss"),
            fmt_inr(be_f, 2),
            (fmt_inr(s2_prof), "loss" if s2_prof < 0 else "gain"),
            f"<span class='status-pill {pill_cls}'>{pill_txt}</span>",
        ])
    tbl_html = soft_orders_table(
        ["City", "Orders / store-night", "Break-even", "Gap", "4-week profit", "Break-even fee", "If full refund lost", "Status"],
        snap_rows, right_align_cols={1, 2, 3, 4, 5, 6},
    )
    blr_prim = float(ss.loc["Bengaluru", "projected_cm_post_total_inr"])
    blr_s1 = float(p6_sens_c[(p6_sens_c["city"] == "Bengaluru") & (p6_sens_c["scenario"].str.startswith("Sens 1 ("))]["profit_4wk_inr"].iloc[0])
    blr_s2 = float(p6_sens_c[(p6_sens_c["city"] == "Bengaluru") & (p6_sens_c["scenario"].str.startswith("Sens 2"))]["profit_4wk_inr"].iloc[0])
    st.markdown(
        f"<div class='b-card'><div class='b-card-head'><h3 class='b-card-title'>City snapshot at ₹25 fee</h3>"
        f"<span class='b-badge'>Projected, weeks 5-8, fixed</span></div>{tbl_html}"
        f"<div class='num-label' style='margin-top:8px;'>Bengaluru stays profitable under the primary rule ({fmt_inr(blr_prim)} / 4 wks) and if cancelled orders incur rider &amp; packaging ({fmt_inr(blr_s1)}), "
        f"but flips negative ({fmt_inr(blr_s2)} / 4 wks) if the full refund amount is lost.</div></div>",
        unsafe_allow_html=True,
    )

    # Risks & What would change it as short rows
    rc1, rc2 = st.columns(2, gap="medium")
    with rc1:
        note_rows_card(
            "Key risks",
            [
                "<strong>City split is a projection:</strong> Assumes free-delivery customers order at the ₹25 paying-group rate.",
                "<strong>Shared riders &amp; households:</strong> Extra orders may slow riders for other orders; households can share accounts.",
                "<strong>Short festive window:</strong> 8 weeks in Oct–Nov cannot measure long-term habit or churn.",
                f"<strong>Higher night refunds:</strong> By <strong>order count</strong>, {ref_rates['night']['count_pct']:.2f}% at night vs {ref_rates['day']['count_pct']:.2f}% day; by <strong>GMV value (Q9)</strong>, {ref_rates['night']['value_pct']:.2f}% at night vs {ref_rates['day']['value_pct']:.2f}% day (most refunds are partial).",
                "<strong>No app-visit data:</strong> Conversion uses assigned customers, not app sessions.",
            ],
            dot_color=LOSS_RED,
        )
    with rc2:
        note_rows_card(
            "What would change this decision",
            [
                "<strong>Mumbai 4-week trial:</strong> Keep only if average hits 38+ delivered orders/store-night at ₹25+ (40+ if cancelled orders carry costs).",
                "<strong>Full-refund liability:</strong> If Zippto absorbs 100% of refunded value, Bengaluru flips negative — raise fee to ₹30–₹35 or exit.",
                "<strong>Hub pilot (Gurugram &amp; Hyderabad):</strong> Keep 1–2 hub stores per city only if 15-min delivery holds with 85–100% order retention.",
                "<strong>Cost or fee change:</strong> Cutting night rider pay by ₹15 or charging over ₹36 makes all 4 cities break even combined.",
                "<strong>Post-festive habit proof:</strong> Revisit a targeted promotion only if long-term retention clearly improves.",
            ],
            dot_color=GREEN,
        )

    # Dynamic deterministic recommendation check across accounting scenarios (collapsed by default)
    with st.expander("Check recommendations under alternative refund accounting rules"):
        sc_keys = ["literal_cost_sheet", "refund_adjusted", "full_refund_liability"]
        chosen_sc = st.radio(
            "Accounting rule",
            sc_keys,
            index=1,
            format_func=lambda k: SCENARIO_META[k]["short_label"],
            horizontal=True,
            key="decision_rec_scenario",
        )
        rec = generate_recommendations(chosen_sc)
        st.caption(f"Fee rule: {rec['fee_recommendation']['action']} — {rec['fee_recommendation']['evidence']}")
        rec_rows = []
        for c in rec["city_recommendations"]:
            p_val = float(c["projected_profit_4wk"])
            rec_rows.append([
                c["city"],
                f"{float(c['observed_orders_sn']):.2f}",
                f"{float(c['breakeven_orders_sn']):.1f}",
                (fmt_inr(p_val, 0), "gain" if p_val >= 0 else "loss"),
                c["action"],
                c["review_condition"],
            ])
        st.markdown(
            clean_html_table(
                ["City", "Orders / store-night", "Break-even", "4-week profit", "Rule-based action", "Review trigger"],
                rec_rows,
                right_align_cols={1, 2, 3},
            ),
            unsafe_allow_html=True,
        )
        st.caption("All outputs are computed deterministically from verified unit economics and control-scaled Weeks 5–8 demand — no LLM guesswork.")


def render_drilldown(cube_f: pd.DataFrame, kpis: dict, scope_label: str, data: dict | None = None) -> None:
    page_header("Drill-down", scope_label)
    if kpis["empty"]:
        _empty_state()
        return

    # City selector card strip (replaces city dropdown; respects all active filters)
    avail_cities = sorted(cube_f["city"].unique().tolist())
    if "drill_city" not in st.session_state or st.session_state["drill_city"] not in avail_cities:
        st.session_state["drill_city"] = avail_cities[0]

    night_sub = cube_f[cube_f["hour_band"] == "Night (00-04)"]
    night_by_city = (
        night_sub.groupby("city", observed=True)
        .agg(night_orders=("delivered_orders", "sum"), night_cm_post=("cm_post_total", "sum"))
        .to_dict(orient="index")
    )
    st.markdown("<div class='filter-label' style='margin-bottom:6px;'>Select city</div>", unsafe_allow_html=True)
    strip_cols = st.columns(len(avail_cities), gap="small")
    for idx, city in enumerate(avail_cities):
        stats_c = night_by_city.get(city, {"night_orders": 0, "night_cm_post": 0.0})
        n_ord = int(stats_c["night_orders"])
        n_cm_str = fmt_inr(float(stats_c["night_cm_post"]) / n_ord, 2) if n_ord > 0 else "—"
        is_sel = city == st.session_state["drill_city"]
        key = f"dd_city_active_{city.lower()}" if is_sel else f"dd_city_{city.lower()}"
        label = f"{city}\nNight orders: {fmt_indian_num(n_ord)}\nMargin / night order: {n_cm_str}"
        if strip_cols[idx].button(label, key=key, width="stretch"):
            st.session_state["drill_city"] = city
            st.rerun()

    drill_city = st.session_state["drill_city"]
    city_df = cube_f[cube_f["city"] == drill_city]
    store_opts = sorted(city_df["store_id"].unique().tolist())
    c_sel = st.columns([1.4, 2.6])
    drill_store = c_sel[0].selectbox("Store", [f"All stores in {drill_city}"] + store_opts)

    l1 = cube_f.groupby("city", observed=True)["cm_post_total"].sum().reset_index()
    l2 = (
        city_df.groupby(["store_id", "night_enabled"], observed=True)
        .agg(
            placed_orders=("placed_orders", "sum"),
            delivered_orders=("delivered_orders", "sum"),
            cancelled_orders=("cancelled_orders", "sum"),
            refunded_orders=("refunded_orders", "sum"),
            gross_gmv=("gross_gmv", "sum"),
            net_gmv=("net_gmv", "sum"),
            night_store_cost=("night_store_cost", "sum"),
            cm_post_total=("cm_post_total", "sum"),
            on_time_orders=("on_time_orders", "sum"),
        )
        .reset_index().sort_values("store_id")
    )
    l2["hours"] = l2["night_enabled"].map({True: "Night + Day", False: "Day only"})
    l2["cm_per_d"] = l2["cm_post_total"] / l2["delivered_orders"].replace(0, float("nan"))
    l2["on_time_pct"] = l2["on_time_orders"] / l2["delivered_orders"].replace(0, float("nan")) * 100.0
    l2["cancel_pct"] = l2["cancelled_orders"] / l2["placed_orders"].replace(0, float("nan")) * 100.0
    l2["refund_cnt_pct"] = l2["refunded_orders"] / l2["delivered_orders"].replace(0, float("nan")) * 100.0
    l2["refund_val_pct"] = (l2["gross_gmv"] - l2["net_gmv"]) / l2["gross_gmv"].replace(0, float("nan")) * 100.0

    hr_src = city_df if drill_store.startswith("All stores") else city_df[city_df["store_id"] == drill_store]
    l3 = (
        hr_src.groupby("order_hour_ist", observed=True)
        .agg(delivered_orders=("delivered_orders", "sum"), cm_post_total=("cm_post_total", "sum"))
        .reset_index().sort_values("order_hour_ist")
    )
    l3["cm_per_d"] = l3["cm_post_total"] / l3["delivered_orders"]

    top_l, top_r = st.columns(2, gap="medium")
    with top_l:
        with st.container(border=True):
            card_header("Margin after store cost by city", badge="Filtered")
            fig = go.Figure(go.Bar(x=l1["city"], y=l1["cm_post_total"], marker_color=BLUE_A, text=[fmt_inr(v, 0) for v in l1["cm_post_total"]], textposition="outside"))
            apply_indian_rupee_ticks(fig, "y", float(l1["cm_post_total"].min()), float(l1["cm_post_total"].max()) * 1.15)
            st.plotly_chart(_styled_plotly(fig, height=260), width="stretch", config={"displayModeBar": False})
    with top_r:
        with st.container(border=True):
            card_header(f"Delivered orders by store · {drill_city}", badge="Filtered")
            fig = px.bar(l2, x="store_id", y="delivered_orders", color="hours", color_discrete_map={"Night + Day": GREEN, "Day only": "#94A3B8"}, labels={"store_id": "", "delivered_orders": "Orders", "hours": ""})
            st.plotly_chart(_styled_plotly(fig, height=260), width="stretch", config={"displayModeBar": False})

    # Store table (includes cancellation %, refund % count & GMV value)
    rows = [[
        r.store_id, r.hours, fmt_indian_num(int(r.delivered_orders)), fmt_inr(r.gross_gmv),
        f"{r.cancel_pct:.2f}%" if pd.notna(r.cancel_pct) else "—",
        f"{r.refund_cnt_pct:.2f}%" if pd.notna(r.refund_cnt_pct) else "—",
        f"{r.refund_val_pct:.2f}%" if pd.notna(r.refund_val_pct) else "—",
        fmt_inr(r.night_store_cost), (fmt_inr(r.cm_per_d, 2) if pd.notna(r.cm_per_d) else "—", "loss" if (pd.notna(r.cm_per_d) and r.cm_per_d < 0) else ""),
        (fmt_inr(r.cm_post_total), "loss" if r.cm_post_total < 0 else ""), f"{r.on_time_pct:.2f}%" if pd.notna(r.on_time_pct) else "—",
    ] for r in l2.itertuples()]
    st.markdown(
        f"<div class='b-card'><div class='b-card-head'><h3 class='b-card-title'>Store breakdown · {drill_city}</h3><span class='b-badge'>Filtered</span></div>"
        + clean_html_table(["Store", "Hours", "Orders", "Gross GMV", "Cancel %", "Ref cnt %", "Ref GMV %", "Night store cost", "Margin / order", "Total margin", "On-time %"], rows, right_align_cols={2, 3, 4, 5, 6, 7, 8, 9, 10})
        + "</div>",
        unsafe_allow_html=True,
    )
    st.markdown("<div style='height:16px;'></div>", unsafe_allow_html=True)

    # Night store profitability vs ₹25 steady-state break-even target (Fixed: since launch)
    if data is not None and "sn_fact" in data and "be_city_ctrl" in data:
        sn_c = data["sn_fact"][data["sn_fact"]["city"] == drill_city]
        be_row = data["be_city_ctrl"][(data["be_city_ctrl"]["window"].str.startswith("Steady")) & (data["be_city_ctrl"]["city"] == drill_city)].iloc[0]
        be_target = float(be_row["breakeven_deliv_per_store_night"])
        if not sn_c.empty:
            sn_s = sn_c.groupby("store_id", as_index=False).agg(
                nights=("order_date_ist", "count"),
                deliv=("delivered_orders", "sum"),
                cm_post=("cm_post_fixed", "sum"),
            )
            sn_s["deliv_per_sn"] = sn_s["deliv"] / sn_s["nights"]
            with st.container(border=True):
                card_header(f"Night store volume vs ₹25 break-even · {drill_city}", badge="Fixed: since launch (W9–W16)")
                fig_ns = go.Figure(go.Bar(
                    x=sn_s["store_id"], y=sn_s["deliv_per_sn"],
                    marker_color=[GREEN if v >= be_target else LOSS_RED for v in sn_s["deliv_per_sn"]],
                    text=[f"{v:.1f} ({fmt_inr(c, 0)})" for v, c in zip(sn_s["deliv_per_sn"], sn_s["cm_post"])],
                    textposition="outside",
                ))
                fig_ns.add_hline(y=be_target, line_dash="dash", line_color=BLUE_B, annotation_text=f"₹25 BE: {be_target:.1f}/sn", annotation_position="top right")
                fig_ns.update_layout(yaxis_range=[0, max(float(sn_s["deliv_per_sn"].max()), be_target) * 1.28], yaxis_title="Delivered orders / store-night")
                st.plotly_chart(_styled_plotly(fig_ns, height=230), width="stretch", config={"displayModeBar": False})

    h1, h2 = st.columns(2, gap="medium")
    with h1:
        with st.container(border=True):
            card_header(f"Orders by hour · {drill_store}", badge="IST · 04–06 closed")
            fig = go.Figure(go.Bar(x=l3["order_hour_ist"], y=l3["delivered_orders"], marker_color=GREEN))
            fig.update_layout(xaxis_title="Hour (IST)", yaxis_title="Delivered orders")
            st.plotly_chart(_styled_plotly(fig, height=250), width="stretch", config={"displayModeBar": False})
    with h2:
        with st.container(border=True):
            card_header(f"Margin / order by hour · {drill_store}", badge="IST")
            fig = go.Figure(go.Bar(x=l3["order_hour_ist"], y=l3["cm_per_d"], marker_color=[LOSS_RED if v < 0 else BLUE_A for v in l3["cm_per_d"]]))
            fig.add_hline(y=0, line_color="#94A3B8", line_width=1)
            fig.update_layout(xaxis_title="Hour (IST)", yaxis_tickprefix="₹")
            st.plotly_chart(_styled_plotly(fig, height=250), width="stretch", config={"displayModeBar": False})

    # Heatmaps + Filtered CSV Export (Phase 3.4 enhancement)
    hm1, hm2 = st.columns(2, gap="medium")
    with hm1:
        with st.container(border=True):
            card_header("City × hour margin / order heatmap", badge="Filtered")
            ch = cube_f.groupby(["city", "order_hour_ist"], observed=True).agg(d=("delivered_orders", "sum"), cm=("cm_post_total", "sum")).reset_index()
            ch["cm_d"] = ch["cm"] / ch["d"].replace(0, float("nan"))
            piv_ch = ch.pivot(index="city", columns="order_hour_ist", values="cm_d")
            fig = go.Figure(go.Heatmap(
                z=piv_ch.values, x=[f"{int(h):02d}" for h in piv_ch.columns], y=piv_ch.index.tolist(),
                colorscale=[[0.0, "#FEE2E2"], [0.35, "#FEF3C7"], [0.65, "#DBEAFE"], [1.0, "#1D4ED8"]],
                hovertemplate="<b>%{y} · %{x}:00 IST</b><br>Margin/order: ₹%{z:.2f}<extra></extra>",
            ))
            st.plotly_chart(_styled_plotly(fig, height=230), width="stretch", config={"displayModeBar": False})
    with hm2:
        with st.container(border=True):
            card_header(f"Store × week orders heatmap · {drill_city}", badge="Filtered")
            sw = city_df.groupby(["store_id", "week_num"], observed=True)["delivered_orders"].sum().reset_index()
            piv_sw = sw.pivot(index="store_id", columns="week_num", values="delivered_orders").fillna(0)
            fig = go.Figure(go.Heatmap(
                z=piv_sw.values, x=[f"W{int(w)}" for w in piv_sw.columns], y=piv_sw.index.tolist(),
                colorscale=[[0.0, "#EFF6FF"], [0.5, "#60A5FA"], [1.0, "#1E3A8A"]],
                hovertemplate="<b>%{y} · %{x}</b><br>Delivered: %{z:,.0f}<extra></extra>",
            ))
            st.plotly_chart(_styled_plotly(fig, height=230), width="stretch", config={"displayModeBar": False})

    st.download_button(
        "Download filtered store breakdown (CSV)",
        data=l2.to_csv(index=False).encode("utf-8"),
        file_name=f"zippto_{drill_city.lower()}_stores_filtered.csv",
        mime="text/csv",
        key="dl_drill_stores",
    )


def render_economics(data: dict) -> None:
    page_header("Economics", "Fixed: since launch & full 16 weeks")

    # Accounting scenario selector (A / B / C — never overwrites historical actuals!)
    sel_scen = st.selectbox(
        "Accounting scenario basis (Scenarios A / B / C)",
        options=list(SCENARIO_META.keys()),
        format_func=lambda k: SCENARIO_META[k]["label"],
        index=1,
        key="econ_scen_sel",
    )
    sc_df = data["p2_scen"]
    sr = sc_df[sc_df["scenario"] == sel_scen].iloc[0]
    ek = st.columns(4, gap="medium")
    with ek[0]:
        small_kpi_card("Night net revenue", fmt_inr(sr["night_net_revenue"], 0), f"Gross GMV {fmt_inr(sr['night_gross_gmv'], 0)} · Ref {fmt_inr(sr['night_refund_gmv'], 0)}", badge=f"Scenario {sr['code']}")
    with ek[1]:
        small_kpi_card("Night CM pre-fixed", fmt_inr(sr["night_cm_pre_per_deliv"], 2), f"Total {fmt_inr(sr['night_cm_pre_total'], 0)} · Rider+Pkg {fmt_inr(sr['night_rider_cost'] + sr['night_packaging_cost'], 0)}", badge=f"Scenario {sr['code']}")
    with ek[2]:
        small_kpi_card("Night CM post-fixed", fmt_inr(sr["night_cm_post_per_deliv"], 2), f"Total {fmt_inr(sr['night_cm_post_total'], 0)} · Fixed {fmt_inr(sr['night_fixed_cost'], 0)}", badge=f"Scenario {sr['code']}", value_class="num-loss")
    with ek[3]:
        small_kpi_card("Worst city (Q7)", str(sr["worst_night_city"]), f"{fmt_inr(sr['worst_night_city_cm_per_deliv'], 2)}/order · Day Q6 {fmt_inr(sr['day_post_cm_per_deliv'], 2)}", badge=f"Scenario {sr['code']}")

    sc_rows = [[
        f"{r.code}. {r.short_label}", r.formula,
        fmt_inr(r.night_cm_pre_per_deliv, 2), (fmt_inr(r.night_cm_post_per_deliv, 2), "loss"),
        (fmt_inr(r.night_cm_post_total, 0), "loss"), fmt_inr(r.day_post_cm_per_deliv, 2),
        f"{r.worst_night_city} ({fmt_inr(r.worst_night_city_cm_per_deliv, 2)})",
    ] for r in sc_df.itertuples()]
    st.markdown(
        "<div class='b-card'><div class='b-card-head'><h3 class='b-card-title'>Official accounting scenarios comparison (Q6 &amp; Q7)</h3>"
        "<span class='b-badge'>896 store-nights · incl. 0-order nights</span></div>"
        + clean_html_table(["Scenario", "Formula", "Night pre/ord", "Night post/ord", "Night total", "Day Q6/ord", "Worst city (Q7)"], sc_rows, right_align_cols={2, 3, 4, 5})
        + "</div>",
        unsafe_allow_html=True,
    )

    be_c = data["be_city_ctrl"].copy()
    be_c["win"] = be_c["window"].map({"All 8 wks (W1-W8 post)": "All 8 weeks", "Steady state (W5-W8 post)": "Weeks 5–8"})

    with st.container(key="econ_top"):
        c1, c2 = st.columns([1.25, 1.0], gap="medium")
        with c1:
            with st.container(border=True):
                card_header("Projected night profit at ₹25 fee", badge="Paying-group rate")
                fig = px.bar(
                    be_c[be_c["city"] != "ALL 4 CITIES"], x="city", y="projected_cm_post_total_inr", color="win", barmode="group",
                    color_discrete_map={"All 8 weeks": "#CBD5E1", "Weeks 5–8": BLUE_A},
                    labels={"city": "", "projected_cm_post_total_inr": "Profit after store cost (₹)", "win": ""},
                )
                fig.add_hline(y=0, line_color="#94A3B8", line_width=1)
                p_vals = be_c[be_c["city"] != "ALL 4 CITIES"]["projected_cm_post_total_inr"]
                apply_indian_rupee_ticks(fig, "y", float(p_vals.min()), float(p_vals.max()))
                fig.update_layout(legend=dict(orientation="h", y=1.08, x=0.5, xanchor="center"))
                st.plotly_chart(_styled_plotly(fig, height=270), width="stretch", config={"displayModeBar": False})

        with c2:
            with st.container(border=True):
                card_header("Alternative accounting rules", badge="All negative after store cost")
                sens = data["sens"].copy()
                sens["label"] = sens["scenario"].apply(_plain_scenario)
                fig = go.Figure(go.Bar(
                    y=sens["label"], x=sens["night_cm_post_total_inr"], orientation="h",
                    marker_color=LOSS_RED,
                    text=[fmt_inr(v, 0) for v in sens["night_cm_post_total_inr"]],
                    textposition="auto",
                ))
                fig.add_vline(x=0, line_color="#94A3B8", line_width=1)
                apply_indian_rupee_ticks(fig, "x", float(sens["night_cm_post_total_inr"].min()), 0.0)
                fig.update_layout(yaxis=dict(autorange="reversed"))
                st.plotly_chart(_styled_plotly(fig, height=270), width="stretch", config={"displayModeBar": False})

    # Hub consolidation table (moved here from Decision!)
    hub_rows = []
    for r in data["p6_hub"].itertuples():
        prof = float(r.projected_cm_post_4wk_inr)
        hub_rows.append([
            r.city, str(int(r.hub_stores)), f"{int(r.volume_retained_pct)}%",
            f"{float(r.deliv_per_hub_night):.2f}", f"{float(r.breakeven_per_hub_night):.1f}",
            fmt_inr(r.fixed_cost_4wk_inr), (fmt_inr(prof), "gain" if prof >= 0 else "loss"),
            ("Yes", "gain") if r.breaks_even else ("No", "loss"),
        ])
    st.markdown(
        "<div class='b-card'><div class='b-card-head'><h3 class='b-card-title'>Hub consolidation check (Gurugram &amp; Hyderabad)</h3>"
        "<span class='b-badge'>Fixed: steady state W5–W8</span></div>"
        + clean_html_table(["City", "Hub stores", "Retained", "Orders / hub-night", "Break-even", "4-wk store cost", "4-wk profit", "Breaks even?"], hub_rows, right_align_cols={1, 2, 3, 4, 5, 6})
        + "<div class='num-label' style='margin-top:8px;'>Fewer hubs raise delivery distance; store coordinates are not available to verify whether the 15-minute night promise still holds.</div></div>",
        unsafe_allow_html=True,
    )

    # Full city x hour-band table + technical notes (moved here from Decision!)
    with st.expander("Full city × hour-band margin table", expanded=False):
        cb_rows = [[
            r.city, r.hour_band, fmt_indian_num(int(r.delivered_orders)), fmt_inr(r.gross_gmv),
            fmt_inr(r.aov_gross, 2), fmt_inr(r.cm_pre_per_deliv, 2), fmt_inr(r.night_cost_per_deliv, 2),
            (fmt_inr(r.cm_post_per_deliv, 2), "loss" if r.cm_post_per_deliv < 0 else ""),
            (fmt_inr(r.cm_post_total), "loss" if r.cm_post_total < 0 else ""),
        ] for r in data["city_band"].itertuples()]
        st.markdown(
            clean_html_table(["City", "Hour band", "Orders", "Gross GMV", "AOV", "Before store cost / order", "Store cost / order", "After store cost / order", "Total after store cost"], cb_rows, right_align_cols={2, 3, 4, 5, 6, 7, 8}),
            unsafe_allow_html=True,
        )

    with st.expander("Technical notes & methodology", expanded=False):
        eff = data["exp_eff"]
        all_cm_adj = eff[(eff["segment"] == "Overall") & (eff["metric"] == "CM pre fixed / assigned cust (Rs)") & (eff["method"].str.startswith("CUPED"))].iloc[0]
        did_ord = data["did"][data["did"]["outcome"].str.startswith("All-hours delivered")].iloc[0]
        did_day = data["did"][data["did"]["outcome"].str.startswith("Day-only delivered")].iloc[0]
        p6_sens_c = data["p6_sens_c"]
        ss_blr_prim = float(data["be_city_ctrl"][(data["be_city_ctrl"]["window"].str.startswith("Steady")) & (data["be_city_ctrl"]["city"] == "Bengaluru")]["projected_cm_post_total_inr"].iloc[0])
        s1_blr = float(p6_sens_c[(p6_sens_c["city"] == "Bengaluru") & (p6_sens_c["scenario"].str.startswith("Sens 1 ("))]["profit_4wk_inr"].iloc[0])
        s2_blr = float(p6_sens_c[(p6_sens_c["city"] == "Bengaluru") & (p6_sens_c["scenario"].str.startswith("Sens 2"))]["profit_4wk_inr"].iloc[0])
        mum_be_fee = float(data["p6_fee_c"].loc[data["p6_fee_c"]["city"] == "Mumbai", "breakeven_fee_inr"].iloc[0])
        sn_fix = float(data["p2_sum"]["store_nights"]["total_night_store_cost_inr"])
        sn_stores = int(data["p2_sum"]["store_nights"]["night_enabled_stores"])
        sn_nights = int(data["p2_sum"]["store_nights"]["post_launch_nights"])
        st.markdown(
            f"- **Bengaluru ₹25 sensitivity:** {fmt_inr(ss_blr_prim)} primary, {fmt_inr(s1_blr)} if cancelled orders incur rider & packaging, {fmt_inr(s2_blr)} if full refund is lost. Mumbai steady-state break-even fee: **{fmt_inr(mum_be_fee, 2)}**.\n"
            f"- **Free-delivery all-hours impact (baseline-adjusted):** {fmt_inr(all_cm_adj['diff'], 2)} per assigned customer (95% CI `[{all_cm_adj['ci_low']:.2f}, {all_cm_adj['ci_high']:.2f}]`, p = {fmt_pvalue(all_cm_adj['p_raw'])}).\n"
            f"- **Store launch comparison vs daytime-only stores:** {did_ord['did_estimate']:+.2f} all-hours orders/store-day (p = {fmt_pvalue(did_ord['p_value'])}); daytime-only {did_day['did_estimate']:+.2f} (p = {fmt_pvalue(did_day['p_value'])}).\n"
            f"- **Fixed night store cost rule:** ₹2,300 × {sn_stores} night-enabled stores × {sn_nights} nights = {fmt_inr(sn_fix, 0)} (zero empty store-nights), spread across delivered night orders.\n"
            "- **GMV rule:** Excludes cancelled orders; Gross and Net GMV (after refunds) are always shown separately."
        )


def render_experiment(data: dict) -> None:
    page_header("Experiment", "Fixed: since launch (28 Sep – 22 Nov 2026)")

    eff = data["exp_eff"]
    picks = [
        ("Night (00-04)", "CM pre fixed / assigned cust (Rs)", "Night margin per customer (before store cost)", "inr"),
        ("Night (00-04)", "Delivered orders / assigned cust", "Night delivered orders per customer", "num"),
        ("Night (00-04)", "Conversion (>=1 deliv order)", "Night % ordering at least once", "pct"),
        ("Day (06-00)", "CM / assigned cust (Rs)", "Daytime margin per customer", "inr"),
        ("Day (06-00)", "Delivered orders / assigned cust", "Daytime delivered orders per customer", "num"),
        ("Overall", "CM pre fixed / assigned cust (Rs)", "All-hours margin per customer (before store cost)", "inr"),
        ("Overall", "Delivered orders / assigned cust", "All-hours delivered orders per customer", "num"),
        ("Overall", "Conversion (>=1 deliv order)", "Overall % ordering at least once", "pct"),
    ]
    rows = []
    for seg, metric, label, kind in picks:
        r = eff[(eff["segment"] == seg) & (eff["metric"] == metric) & (eff["method"].str.startswith("CUPED"))].iloc[0]
        if kind == "inr":
            cs, ts, ds = fmt_inr(r["control"], 2), fmt_inr(r["treatment"], 2), fmt_inr(r["diff"], 2)
        elif kind == "pct":
            cs, ts, ds = f"{r['control']*100:.2f}%", f"{r['treatment']*100:.2f}%", f"{r['diff']*100:+.2f} pp"
        else:
            cs, ts, ds = f"{r['control']:.3f}", f"{r['treatment']:.3f}", f"{r['diff']:+.3f}"
        d_cls = "loss" if (kind == "inr" and float(r["diff"]) < 0 and float(r["p_raw"]) < 0.05) else ("gain" if (float(r["diff"]) > 0 and float(r["p_raw"]) < 0.05) else "")
        res_lbl = "Clearly different" if float(r["p_raw"]) < 0.05 else "No clear difference"
        rows.append([label, cs, ts, (ds, d_cls), res_lbl])

    st.markdown(
        "<div class='b-card'><div class='b-card-head'><h3 class='b-card-title'>Free-delivery test summary (42,000 assigned customers)</h3>"
        "<span class='b-badge'>Baseline-adjusted</span></div>"
        + clean_html_table(["Measure", "Paid ₹25 fee", "Free delivery (₹0)", "Difference", "Result"], rows, right_align_cols={1, 2, 3})
        + "<div class='num-label' style='margin-top:8px;'>Includes all assigned customers (even those with zero orders). Fixed night store cost is shared equally per customer, so it cancels out of the comparison.</div></div>",
        unsafe_allow_html=True,
    )

    c1, c2 = st.columns([1.22, 1.0], gap="medium")
    with c1:
        with st.container(border=True):
            hdr_l, hdr_r = st.columns([2.2, 1.0])
            with hdr_l:
                card_header("Fee test trend")
            with hdr_r:
                sel_wk_lbl = st.selectbox(
                    "Highlight week",
                    options=[f"W{w}" for w in range(1, 9)],
                    index=7,  # default W8
                    label_visibility="collapsed",
                    key="fee_trend_week",
                )
            sel_wk = int(sel_wk_lbl[1:])
            with st.container(key="fee_trend_inner"):
                st.plotly_chart(fee_test_trend_chart(data["novelty"], selected_week=sel_wk), width="stretch", config={"displayModeBar": False})
            st.markdown(
                "<div class='num-label' style='margin-top:8px;'>Weekly night delivered orders per assigned customer (straight lines, no smoothing). "
                "The week dropdown moves the dashed marker above. <strong>Scope:</strong> Fixed — all 42,000 assigned customers, night hours (00:00–04:00 IST), <strong>Exp W1–W8</strong> (dataset W9–W16).</div>",
                unsafe_allow_html=True,
            )
    with c2:
        with st.container(border=True):
            card_header("Night-enabled vs daytime-only stores", badge="₹ / store-day · W1–W16")
            dw = data["did_wk"]
            fig = go.Figure()
            fig.add_trace(go.Scatter(x=dw["week_num"], y=dw["all_cm_pre_diff"], mode="lines+markers", name="Before store cost", line=dict(color=GREEN, width=2.2)))
            fig.add_trace(go.Scatter(x=dw["week_num"], y=dw["all_cm_post_diff"], mode="lines+markers", name="After store cost", line=dict(color=LOSS_RED, width=2.2)))
            fig.add_vline(x=8.5, line_dash="dash", line_color="#94A3B8", annotation_text="Launch", annotation_position="bottom right")
            fig.add_hline(y=0, line_color="#94A3B8", line_width=1)
            fig.update_layout(yaxis_tickprefix="₹", xaxis_title="Dataset week (W1–W8 pre, W9–W16 post)", legend=dict(orientation="h", y=1.14, x=0.5, xanchor="center"))
            st.plotly_chart(_styled_plotly(fig, height=250), width="stretch", config={"displayModeBar": False})

    # Forest plot (comparable ₹/assigned customer CUPED 95% CIs) & Weekly treatment-effect uncertainty chart
    fu1, fu2 = st.columns(2, gap="medium")
    with fu1:
        with st.container(border=True):
            card_header("Margin effect forest plot (95% CI)", badge="CUPED · ₹ / assigned customer")
            fp_specs = [
                ("Night (00-04)", "CM pre fixed / assigned cust (Rs)", "Night CM (pre-cost)"),
                ("Day (06-00)", "CM / assigned cust (Rs)", "Daytime CM"),
                ("Overall", "CM pre fixed / assigned cust (Rs)", "All-hours CM (pre-cost)"),
            ]
            fp_rows = []
            for seg, met, lbl in fp_specs:
                rr = eff[(eff["segment"] == seg) & (eff["metric"] == met) & (eff["method"].str.startswith("CUPED"))].iloc[0]
                fp_rows.append((lbl, float(rr["diff"]), float(rr["ci_low"]), float(rr["ci_high"])))
            fig_fp = go.Figure(go.Scatter(
                x=[x[1] for x in fp_rows],
                y=[x[0] for x in fp_rows],
                mode="markers",
                marker=dict(size=10, color=[LOSS_RED if x[1] < 0 else GREEN for x in fp_rows]),
                error_x=dict(
                    type="data", symmetric=False,
                    array=[x[3] - x[1] for x in fp_rows],
                    arrayminus=[x[1] - x[2] for x in fp_rows],
                    color="#475569", thickness=2,
                ),
                hovertemplate="<b>%{y}</b><br>Diff: ₹%{x:.2f}/cust<extra></extra>",
            ))
            fig_fp.add_vline(x=0, line_dash="dash", line_color="#94A3B8")
            fig_fp.update_layout(xaxis_title="Free delivery − Paid ₹25 (₹ / assigned customer)", xaxis_tickprefix="₹")
            st.plotly_chart(_styled_plotly(fig_fp, height=230), width="stretch", config={"displayModeBar": False})
    with fu2:
        with st.container(border=True):
            card_header("Weekly night order lift ± 95% CI", badge="Exp W1–W8 (W9–W16)")
            nov = data["novelty"]
            fig_nw = go.Figure(go.Scatter(
                x=[f"Exp W{int(w)}" for w in nov["exp_week"]],
                y=nov["night_orders_diff"],
                mode="lines+markers",
                line=dict(color=PINK, width=2.2),
                error_y=dict(type="data", array=1.96 * nov["night_orders_se"], color="#64748B", thickness=1.5),
                hovertemplate="<b>%{x}</b><br>Lift: %{y:+.4f} orders/cust<extra></extra>",
            ))
            fig_nw.add_hline(y=0, line_dash="dash", line_color="#94A3B8")
            fig_nw.update_layout(yaxis_title="Orders / assigned customer (T − C)")
            st.plotly_chart(_styled_plotly(fig_nw, height=230), width="stretch", config={"displayModeBar": False})

    with st.expander("Experiment guardrails, MDE, exploratory city effects & balance chart", expanded=False):
        p4_sum = data["p4_sum"]
        st.markdown(
            f"- **Sample ratio check:** {fmt_indian_num(p4_sum['srm']['n_free_delivery'])} free delivery vs {fmt_indian_num(p4_sum['srm']['n_control'])} control (p = {fmt_pvalue(p4_sum['srm']['p_value'])}). City balance p = {fmt_pvalue(p4_sum['city_balance']['p_value'])}. "
            "*(Note: nonsignificant checks do not prove perfect randomisation.)*"
        )
        b_df = data["balance"].dropna(subset=["smd"])
        fig_smd = go.Figure(go.Bar(y=b_df["variable"], x=b_df["smd"], orientation="h", marker_color=BLUE_A))
        fig_smd.add_vline(x=-0.1, line_dash="dot", line_color="#94A3B8")
        fig_smd.add_vline(x=0.1, line_dash="dot", line_color="#94A3B8")
        fig_smd.update_layout(xaxis_title="Standardized Mean Difference (|SMD| < 0.10 rule of thumb)", xaxis_range=[-0.14, 0.14])
        st.plotly_chart(_styled_plotly(fig_smd, height=210), width="stretch", config={"displayModeBar": False})

        st.markdown("**Operational guardrails (post-launch: refund, cancel, on-time)**")
        gd = data["p4_guard"].copy()
        gd["p_value"] = gd["p_value"].map(fmt_pvalue)
        st.dataframe(gd, width="stretch", hide_index=True)

        st.markdown("**Minimum Detectable Effect (80% power, α = 0.05 two-sided, control SD)**")
        st.dataframe(data["p4_mde"], width="stretch", hide_index=True)

        st.markdown("**Exploratory city-level treatment effects (unadjusted — NOT separate city RCTs)**")
        ce = data["p4_city_eff"].copy()
        ce["p_value"] = ce["p_value"].map(fmt_pvalue)
        st.dataframe(ce, width="stretch", hide_index=True)

    with st.container(border=True):
        card_header("Store DiD event study (relative to W8, 95% store-clustered CI)", badge="Non-randomised · 28 stores")
        ev = data["p4_event"]
        ev_ord = ev[ev["outcome"].str.startswith("All-hours delivered")].sort_values("rel_week")
        fig_ev = go.Figure()
        fig_ev.add_trace(go.Scatter(
            x=ev_ord["rel_week"], y=ev_ord["estimate"], mode="lines+markers",
            error_y=dict(type="data", symmetric=False, array=ev_ord["ci_high"] - ev_ord["estimate"], arrayminus=ev_ord["estimate"] - ev_ord["ci_low"], color="#64748B"),
            line=dict(color=BLUE_A, width=2.2), marker=dict(size=6), name="Estimate ± 95% CI",
        ))
        fig_ev.add_hline(y=0, line_color="#94A3B8", line_width=1)
        fig_ev.add_vline(x=0.5, line_dash="dash", line_color="#94A3B8", annotation_text="Night launch", annotation_position="top right")
        fig_ev.update_layout(xaxis_title="Weeks relative to W8 (last pre-launch week)", yaxis_title="Δ delivered orders / store-day")
        st.plotly_chart(_styled_plotly(fig_ev, height=250), width="stretch", config={"displayModeBar": False})

    with st.expander("Technical test details (balance table, full CIs & p-values, store regression)", expanded=False):
        all_cm_row = eff[(eff["segment"] == "Overall") & (eff["metric"] == "CM pre fixed / assigned cust (Rs)") & (eff["method"].str.startswith("CUPED"))].iloc[0]
        st.markdown(
            "- **Variance reduction & ratio tests:** Baseline-adjusted with pre-launch Weeks 1–8 (CUPED); ratio metrics cross-checked with delta method and 2,000 customer bootstrap resamples; multiple-test corrections reported with BH-FDR and Bonferroni. "
            f"Tiny p-values are shown in scientific notation (never rounded to `0.0000`). Note: Overall CM pre-fixed lift (`{fmt_inr(all_cm_row['diff'], 2)}/cust`, raw `p = {fmt_pvalue(all_cm_row['p_raw'])}`, `q_BH = {fmt_pvalue(all_cm_row['q_bh_fdr'])}`) does **not** survive stricter Bonferroni (`p = {fmt_pvalue(all_cm_row['p_bonferroni'])}`)."
        )
        eff_disp = eff.copy()
        for pc in ["p_raw", "q_bh_fdr", "p_bonferroni"]:
            eff_disp[pc] = eff_disp[pc].map(fmt_pvalue)
        st.dataframe(data["balance"].round(4), width="stretch", hide_index=True)
        st.dataframe(eff_disp, width="stretch", hide_index=True)
        did_disp = data["did"].copy()
        for pc in ["p_value", "fe_p_value"]:
            did_disp[pc] = did_disp[pc].map(fmt_pvalue)
        st.dataframe(did_disp, width="stretch", hide_index=True)


def render_data_questions(data: dict) -> None:
    page_header("Data & Questions", "All 16 weeks · Cleaned records")

    p3 = data["p3_ans"]
    q_rows = [[str(int(r.q_num)), r.question, (_indianize_rupees(r.answer), ""), r.interpretation] for r in p3.itertuples()]
    st.markdown(
        "<div class='b-card'><div class='b-card-head'><h3 class='b-card-title'>The 12 business questions</h3>"
        "<span class='b-badge'>Delivered orders · Since launch from 28 Sep</span></div>"
        + clean_html_table(["#", "Question", "Answer", "Takeaway"], q_rows)
        + "</div>",
        unsafe_allow_html=True,
    )
    dl_c1, dl_c2 = st.columns([1.2, 1.2])
    dl_c1.download_button(
        "Download all 12 answers + SQL queries (CSV)",
        data=p3.to_csv(index=False).encode("utf-8"),
        file_name="zippto_12_business_questions.csv",
        mime="text/csv",
        key="dl_q12_csv",
        width="stretch",
    )
    sql_bundle = "\n\n".join(
        f"-- Q{int(r.q_num)}: {r.question} ({r.sql_file})\n{str(r.query_sql).strip()}"
        for r in p3.itertuples()
    )
    dl_c2.download_button(
        "Download all 12 DuckDB queries (.sql)",
        data=sql_bundle.encode("utf-8"),
        file_name="zippto_q1_to_q12_queries.sql",
        mime="text/plain",
        key="dl_q12_sql",
        width="stretch",
    )

    p1e = data["p1_extra"]
    dq = st.columns(4, gap="medium")
    with dq[0]:
        small_kpi_card("Raw records", fmt_indian_num(p1e["raw_rows"]), "Before cleaning", badge="Raw")
    with dq[1]:
        small_kpi_card("Clean real orders", fmt_indian_num(p1e["delivered_orders"] + p1e["cancelled_orders"]), f"{fmt_indian_num(p1e['delivered_orders'])} delivered", badge="Cleaned")
    with dq[2]:
        small_kpi_card("Refund entries", fmt_indian_num(p1e["refunds_count"]), "Linked to parent orders", badge="Cleaned")
    with dq[3]:
        t_cnt = int(data["p1_log"].loc[data["p1_log"]["step"] == 5, "rows_affected"].iloc[0])
        small_kpi_card("Test orders removed", fmt_indian_num(t_cnt), "QA traffic excluded", badge="Cleaned")

    with st.container(border=True):
        card_header("Data quality reconciliation funnel", badge="Raw rows → Delivered orders")
        fun_labels = ["Raw orders.csv", "After exact dedup", "After cross-source dedup", "After QA removal", "Real orders (no -R)", "Delivered orders"]
        fun_vals = [
            int(p1e["raw_rows"]),
            int(data["p1_log"].loc[data["p1_log"]["step"] == 1, "rows_after"].iloc[0]),
            int(data["p1_log"].loc[data["p1_log"]["step"] == 4, "rows_after"].iloc[0]),
            int(data["p1_log"].loc[data["p1_log"]["step"] == 5, "rows_after"].iloc[0]),
            int(data["p1_log"].loc[data["p1_log"]["step"] == 6, "rows_after"].iloc[0]),
            int(p1e["delivered_orders"]),
        ]
        fig_f = go.Figure(go.Bar(x=fun_labels, y=fun_vals, marker_color=BLUE_A, text=[fmt_indian_num(v) for v in fun_vals], textposition="outside"))
        fig_f.update_layout(yaxis_range=[0, max(fun_vals) * 1.15])
        st.plotly_chart(_styled_plotly(fig_f, height=230), width="stretch", config={"displayModeBar": False})

    dq_rows = [[
        str(int(r.step)), r.issue, fmt_indian_num(int(r.rows_affected)), r.fix,
        fmt_indian_num(int(r.rows_before)), fmt_indian_num(int(r.rows_after)), fmt_inr(r.gmv_after_inr, 2),
    ] for r in data["p1_log"].itertuples()]
    st.markdown(
        "<div class='b-card'><div class='b-card-head'><h3 class='b-card-title'>Data cleaning log</h3><span class='b-badge'>Step by step</span></div>"
        + clean_html_table(["Step", "Issue found", "Rows affected", "Action taken", "Before", "After", "GMV after"], dq_rows, right_align_cols={0, 2, 4, 5, 6})
        + "</div>",
        unsafe_allow_html=True,
    )

    with st.expander("View SQL queries for all 12 questions", expanded=False):
        for r in p3.itertuples():
            st.markdown(f"**Q{int(r.q_num)}: {r.question}** (`{r.sql_file}`)")
            st.code(r.query_sql, language="sql")


def _sync_streamlit_secrets() -> None:
    """Safely bridge optional LLM keys from Streamlit Secrets into os.environ (never logs values)."""
    try:
        secrets = st.secrets
        for key in ("OPENAI_API_KEY", "GEMINI_API_KEY", "OPENAI_MODEL", "GEMINI_MODEL"):
            if not os.environ.get(key) and key in secrets:
                val = secrets[key]
                if isinstance(val, str) and val.strip():
                    os.environ[key] = val.strip()
    except Exception:
        # No secrets.toml configured locally or running outside Cloud secrets — stay in deterministic mode
        pass


def main() -> None:
    _sync_streamlit_secrets()
    load_css()
    data = load_data()
    cube = data["cube"]
    cust_slice = data["cust_slice"]
    ref_rates = compute_refund_rates(cube)

    active_page = _render_top_nav()
    eff_cities, eff_bands, eff_weeks, eff_groups, scope_label = _render_filter_bar(cube, active_page)

    # Show subtle pre-launch notice when slider only covers W1–W8 (active filter pages only)
    if active_page in ("Overview", "Drill-down") and all(w <= 8 for w in eff_weeks):
        st.markdown(
            "<div class='pre-banner'><strong>Before launch selected (Weeks 1–8, 3 Aug – 27 Sep 2026):</strong> "
            "Night delivery had not launched yet and every order paid ₹15 delivery fee.</div>",
            unsafe_allow_html=True,
        )

    cube_f = filter_cube(cube, eff_cities, eff_bands, eff_weeks, eff_groups)
    cust_f = filter_cust_repeat(cust_slice, eff_cities, eff_bands, eff_weeks, eff_groups)
    kpis = compute_kpis(cube_f, cust_f)

    if active_page == "Overview":
        render_overview(data, cube_f, cust_f, kpis, scope_label)
    elif active_page == "Decision":
        render_decision(data, ref_rates)
    elif active_page == "Drill-down":
        render_drilldown(cube_f, kpis, scope_label, data=data)
    elif active_page == "Economics":
        render_economics(data)
    elif active_page == "Experiment":
        render_experiment(data)
    elif active_page == "Customers":
        render_customers(data)
    elif active_page == "Forecast":
        render_forecast(data)
    elif active_page == "Simulator":
        render_simulator(data)
    elif active_page == "Ask the Data":
        render_ai_analyst(data)
    else:
        render_data_questions(data)


if __name__ == "__main__":
    main()
