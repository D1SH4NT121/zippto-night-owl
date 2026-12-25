"""Isolated Streamlit page renderers for the enhanced Zippto Night Owl modules:
  - Bonus 1: Customer Intelligence & Daytime Purchasing (render_customers)
  - Bonus 2: Four-Week Night Demand Forecast (render_forecast)
  - Phase 7: Business Decision Simulator (render_simulator)
  - Bonus 3: Grounded Read-Only Ask the Data AI Analyst (render_ai_analyst)

Reuses existing Bento card components, styles, Indian formatting, and fixedrange=True charts.
"""
from __future__ import annotations

import json
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from app.components import (
    BLUE_A,
    BLUE_B,
    GREEN,
    LOSS_RED,
    PINK,
    apply_indian_rupee_ticks,
    card_header,
    clean_html_table,
    page_header,
    small_kpi_card,
)
from src.accounting import SCENARIO_META, fmt_pvalue
from src.ai_analyst import answer_question, get_llm_provider
from src.dashboard_metrics import fmt_indian_num, fmt_inr
from src.simulator import SimParams, build_preset_comparison, simulate_scenario


def _splot(fig: go.Figure, height: int = 280) -> go.Figure:
    fig.update_layout(
        height=height,
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
        font=dict(family="Geist, Inter, sans-serif", color="#0F172A", size=11.5),
        margin=dict(l=10, r=12, t=30, b=28),
        hoverlabel=dict(bgcolor="#FFFFFF", bordercolor="rgba(15,23,42,0.12)", font=dict(color="#0F172A", size=12)),
    )
    fig.update_xaxes(fixedrange=True)
    fig.update_yaxes(fixedrange=True)
    return fig


def render_customers(data: dict) -> None:
    page_header("Customers", "Bonus 1 · Night cohorts & daytime purchasing (fixed)")
    st.markdown(
        "<div class='num-label' style='margin:0 2px 12px 2px;'>"
        "Answers whether night delivery adopters subsequently buy more during daytime — separating "
        "<strong>observational matching</strong> from <strong>randomised experiment (causal)</strong> evidence. "
        "Only aggregated metrics are shown (no customer-level rows).</div>",
        unsafe_allow_html=True,
    )

    funnel = data["b1_funnel"]
    freq = data["b1_freq"]
    cohorts = data["b1_cohorts"]
    cross = data["b1_cross"]
    csum = data["b1_csum"]
    bsum = data["b1_sum"]

    adopters_n = int(bsum["n_adopters_total"])
    rep_28_w1 = cohorts.loc[cohorts["cohort_week"] == 1, "night_repeat_28d_pct"].iloc[0]
    att_row = cross[cross["method"].str.startswith("Stratified") & cross["metric"].str.contains("orders")].iloc[0]
    att_cm_row = cross[cross["method"].str.startswith("Stratified") & cross["metric"].str.contains("CM")].iloc[0]
    rct_row = cross[cross["method"].str.startswith("Randomised") & cross["metric"].str.contains("orders")].iloc[0]

    k = st.columns(4, gap="medium")
    with k[0]:
        small_kpi_card("Night adopters", fmt_indian_num(adopters_n), f"{adopters_n / 42000 * 100:.2f}% of 42,000 assigned users", badge="Fixed")
    with k[1]:
        small_kpi_card("W1 28-day repeat", f"{rep_28_w1:.1f}%", "Night repeat in days 1–28 (full follow-up)", badge="Fixed")
    with k[2]:
        small_kpi_card("Matched Δ day", f"{float(att_row['diff']):+.3f}", f"28d risk-set (p = {fmt_pvalue(att_row['p_value'])})", badge="Observational")
    with k[3]:
        small_kpi_card("RCT Δ day orders", f"{float(rct_row['diff']):+.3f}", f"56d CUPED (p = {fmt_pvalue(rct_row['p_value'])})", badge="Causal RCT")

    r1_l, r1_r = st.columns([1.05, 1.0], gap="medium")
    with r1_l:
        with st.container(border=True):
            card_header("Night adoption funnel", badge="42,000 assigned users")
            fig = go.Figure(go.Bar(
                y=funnel["stage"].tolist(),
                x=funnel["customers"].tolist(),
                orientation="h",
                marker_color=[BLUE_B, BLUE_A, "#3B82F6", GREEN, "#15803D"],
                text=[f"{fmt_indian_num(int(r.customers))} ({r.pct_of_assigned:.1f}%)" for r in funnel.itertuples()],
                textposition="auto",
            ))
            fig.update_layout(yaxis=dict(autorange="reversed"), xaxis_title="Customers")
            st.plotly_chart(_splot(fig, height=250), width="stretch", config={"displayModeBar": False})
    with r1_r:
        with st.container(border=True):
            card_header("Night repeat frequency distribution", badge=f"{fmt_indian_num(adopters_n)} adopters")
            fig = go.Figure(go.Bar(
                x=freq["night_orders_bucket"].tolist(),
                y=freq["customers"].tolist(),
                marker_color=BLUE_A,
                text=[f"{fmt_indian_num(int(r.customers))} ({r.pct_of_adopters:.1f}%)" for r in freq.itertuples()],
                textposition="outside",
            ))
            fig.update_layout(yaxis_range=[0, float(freq["customers"].max()) * 1.22], yaxis_title="Customers")
            st.plotly_chart(_splot(fig, height=250), width="stretch", config={"displayModeBar": False})

    # Cohort retention heatmap (right-censored cells shown as NaN / grey — never distorted!)
    r2_l, r2_r = st.columns([1.15, 1.0], gap="medium")
    with r2_l:
        with st.container(border=True):
            card_header("Night repeat cohort heatmap (days 1..W)", badge="Right-censoring handled")
            z = cohorts[["night_repeat_7d_pct", "night_repeat_14d_pct", "night_repeat_28d_pct"]].to_numpy(dtype=float)
            txt = [[f"{v:.1f}%" if np.isfinite(v) else "Incomplete" for v in row] for row in z]
            fig = go.Figure(go.Heatmap(
                z=z,
                x=["7-day window", "14-day window", "28-day window"],
                y=cohorts["cohort_label"].tolist(),
                text=txt,
                texttemplate="%{text}",
                colorscale=[[0.0, "#EFF6FF"], [0.5, "#60A5FA"], [1.0, "#1D4ED8"]],
                zmin=20, zmax=85,
                hovertemplate="<b>%{y} · %{x}</b><br>Night repeat: %{text}<extra></extra>",
                showscale=False,
            ))
            fig.update_layout(yaxis=dict(autorange="reversed"))
            st.plotly_chart(_splot(fig, height=280), width="stretch", config={"displayModeBar": False})
            st.markdown(
                "<div class='num-label'>Later cohorts without full 7/14/28-day follow-up before 22 Nov 2026 are excluded from those denominators (shown as Incomplete).</div>",
                unsafe_allow_html=True,
            )
    with r2_r:
        with st.container(border=True):
            card_header("Any-order vs night-order repeat (full 28d)", badge="Launch W1–W4")
            c4 = cohorts[cohorts["elig_28d"] > 0]
            fig = go.Figure()
            fig.add_trace(go.Bar(name="Any repeat (day or night)", x=c4["cohort_label"], y=c4["any_repeat_28d_pct"], marker_color="#CBD5E1"))
            fig.add_trace(go.Bar(name="Night repeat", x=c4["cohort_label"], y=c4["night_repeat_28d_pct"], marker_color=BLUE_A))
            fig.update_layout(barmode="group", yaxis_range=[0, 108], yaxis_ticksuffix="%", legend=dict(orientation="h", y=1.10, x=0.5, xanchor="center"))
            st.plotly_chart(_splot(fig, height=280), width="stretch", config={"displayModeBar": False})

    # Cross-daypart table (observational vs causal side-by-side!)
    cross_rows = [[
        r.metric, r.method, f"{r.group_a_mean:.3f}", f"{r.group_b_mean:.3f}",
        (f"{r.diff:+.3f} [{r.ci_low:.3f}, {r.ci_high:.3f}]", ""), fmt_pvalue(r.p_value), r.evidence_type,
    ] for r in cross.itertuples()]
    st.markdown(
        "<div class='b-card'><div class='b-card-head'><h3 class='b-card-title'>Cross-daypart analysis: do night users buy more during daytime?</h3>"
        "<span class='b-badge'>Observational vs Causal</span></div>"
        + clean_html_table(["Metric", "Method", "Baseline / Ctrl", "Comparison / Trt", "Diff [95% CI]", "p-value", "Evidence type"], cross_rows, right_align_cols={2, 3, 4, 5})
        + f"<div class='num-label' style='margin-top:8px;'><strong>Bottom line:</strong> Risk-set adoption-week matched 28-day comparison finds no clear extra daytime orders ({float(att_row['diff']):+.3f}, p = {fmt_pvalue(att_row['p_value'])}) and no extra daytime CM ({fmt_inr(att_cm_row['diff'], 2)}, p = {fmt_pvalue(att_cm_row['p_value'])}). "
        "Do <strong>not</strong> claim night adoption causes higher daytime demand from observational differences alone.</div></div>",
        unsafe_allow_html=True,
    )

    cs_rows = [[
        r.segment, fmt_indian_num(int(r.customers)), f"{r.avg_tenure_days:.1f} d",
        f"{r.avg_post_day_orders:.2f}", f"{r.avg_post_night_orders:.2f}",
        fmt_inr(r.avg_post_day_cm, 2), fmt_inr(r.avg_post_night_cm_pre, 2), fmt_inr(r.avg_post_all_cm_pre, 2),
    ] for r in csum.itertuples()]
    st.markdown(
        "<div class='b-card'><div class='b-card-head'><h3 class='b-card-title'>Aggregated customer-level contribution summary (post-launch)</h3>"
        "<span class='b-badge'>Descriptive — self-selected</span></div>"
        + clean_html_table(["Segment", "Customers", "Avg tenure", "Day orders/cust", "Night orders/cust", "Day CM/cust", "Night CM pre/cust", "All CM pre/cust"], cs_rows, right_align_cols={1, 2, 3, 4, 5, 6, 7})
        + f"<div class='num-label' style='margin-top:8px;'>Note: Risk-set matching strata cover {bsum['stratum_coverage_pct']:.1f}% of {fmt_indian_num(int(bsum['n_adopters_with_full_28d']))} full-28d adopters (anchors: {bsum['matched_anchor_date']}). Residual unobservable confounding may remain.</div></div>",
        unsafe_allow_html=True,
    )


def render_forecast(data: dict) -> None:
    page_header("Forecast", "Bonus 2 · 4-week model estimate (23 Nov – 20 Dec 2026)")
    st.markdown(
        "<div class='pre-banner'><strong>Model estimate — not live observed data:</strong> "
        "Built from 56 post-launch days (28 Sep – 22 Nov 2026, festive period) using rolling-origin backtesting (no future leakage). "
        "Blended forecast assumes historical ~50/50 free/paid mix; ₹25 scenario uses W5–W8 control-group steady-state demand (NOT a causal elasticity curve for untested fees).</div>",
        unsafe_allow_html=True,
    )

    comp = data["b2_comp"]
    hf = data["b2_hf"].copy()
    hf["order_date_ist"] = pd.to_datetime(hf["order_date_ist"])
    fsum = data["b2_sum_df"]
    fmeta = data["b2_meta"]

    city_opts = ["ALL 4 CITIES"] + sorted(hf["city"].unique().tolist())
    sel_city = st.selectbox("City view", city_opts, index=0, key="fc_city")

    if sel_city == "ALL 4 CITIES" and (hf["city"] == "ALL 4 CITIES").any():
        # Exact joint vector block-bootstrap intervals (never linear sum of city bounds!)
        plot_df = hf[hf["city"] == "ALL 4 CITIES"].sort_values("order_date_ist")
    elif sel_city == "ALL 4 CITIES":
        plot_df = (
            hf.groupby(["order_date_ist", "kind"], as_index=False)
            .agg(delivered_orders=("delivered_orders", "sum"), lo_80=("lo_80", "sum"), hi_80=("hi_80", "sum"), lo_95=("lo_95", "sum"), hi_95=("hi_95", "sum"))
            .sort_values("order_date_ist")
        )
        plot_df.loc[plot_df["kind"] == "Historical", ["lo_80", "hi_80", "lo_95", "hi_95"]] = np.nan
    else:
        plot_df = hf[hf["city"] == sel_city].sort_values("order_date_ist")

    sr = fsum[fsum["city"] == sel_city].iloc[0]
    rs_pi_txt = (
        f"80% PI [{fmt_indian_num(float(sr['ctrl_rs25_lo_80_4wk']), 0)}, {fmt_indian_num(float(sr['ctrl_rs25_hi_80_4wk']), 0)}]"
        if "ctrl_rs25_lo_80_4wk" in sr.index else f"{sr['orders_per_sn_rs25']:.2f} vs {sr['breakeven_rs25_per_sn']:.1f} BE"
    )
    k = st.columns(4, gap="medium")
    with k[0]:
        small_kpi_card("4-wk blended forecast", fmt_indian_num(float(sr["forecast_orders_4wk"]), 0), f"80% PI [{fmt_indian_num(float(sr['lo_80_4wk']), 0)}, {fmt_indian_num(float(sr['hi_80_4wk']), 0)}]", badge="Estimate")
    with k[1]:
        small_kpi_card("Blended CM (4 wks)", fmt_inr(sr["forecast_cm_post_blended_4wk"], 0), f"{sr['orders_per_sn_blended']:.2f} orders/store-night", badge="Estimate", value_class="num-loss" if float(sr["forecast_cm_post_blended_4wk"]) < 0 else "")
    with k[2]:
        small_kpi_card("₹25 policy (4 wks)", fmt_indian_num(float(sr["ctrl_rs25_orders_4wk"]), 0), rs_pi_txt, badge="Conditional")
    with k[3]:
        small_kpi_card("₹25 CM (4 wks)", fmt_inr(sr["ctrl_rs25_cm_post_4wk"], 0), "After fixed store cost", badge="Conditional", value_class="num-loss" if float(sr["ctrl_rs25_cm_post_4wk"]) < 0 else "num-gain")

    with st.container(border=True):
        card_header(f"Historical vs 4-week night demand forecast · {sel_city}", badge=f"Model: {fmeta['selected_model']}")
        h_df = plot_df[plot_df["kind"] == "Historical"]
        f_df = plot_df[plot_df["kind"] == "Forecast"]
        fig = go.Figure()
        # 95% and 80% prediction interval bands
        fig.add_trace(go.Scatter(x=f_df["order_date_ist"], y=f_df["hi_95"], mode="lines", line=dict(width=0), showlegend=False, hoverinfo="skip"))
        fig.add_trace(go.Scatter(x=f_df["order_date_ist"], y=f_df["lo_95"], mode="lines", line=dict(width=0), fill="tonexty", fillcolor="rgba(22, 99, 246, 0.10)", name="95% interval", hoverinfo="skip"))
        fig.add_trace(go.Scatter(x=f_df["order_date_ist"], y=f_df["hi_80"], mode="lines", line=dict(width=0), showlegend=False, hoverinfo="skip"))
        fig.add_trace(go.Scatter(x=f_df["order_date_ist"], y=f_df["lo_80"], mode="lines", line=dict(width=0), fill="tonexty", fillcolor="rgba(22, 99, 246, 0.20)", name="80% interval", hoverinfo="skip"))
        fig.add_trace(go.Scatter(x=h_df["order_date_ist"], y=h_df["delivered_orders"], mode="lines+markers", name="Actual (historical)", line=dict(color="#0F172A", width=2.2), marker=dict(size=4)))
        fig.add_trace(go.Scatter(x=f_df["order_date_ist"], y=f_df["delivered_orders"], mode="lines+markers", name="Forecast (blended)", line=dict(color=BLUE_A, width=2.4, dash="dash"), marker=dict(size=4.5)))
        if "ctrl_rs25_orders" in f_df.columns and f_df["ctrl_rs25_orders"].notna().any():
            fig.add_trace(go.Scatter(x=f_df["order_date_ist"], y=f_df["ctrl_rs25_orders"], mode="lines", name="Conditional ₹25 (weekday profile)", line=dict(color=GREEN, width=1.9, dash="dot")))
        fig.add_vline(x="2026-11-22 12:00:00", line_dash="dot", line_color="#64748B")
        fig.add_annotation(x="2026-11-23", y=1.01, yref="paper", text="Forecast starts", showarrow=False, font=dict(size=10.5, color="#475569"), xanchor="left")
        fig.update_layout(yaxis_title="Delivered night orders / day", margin=dict(l=10, r=12, t=44, b=28), legend=dict(orientation="h", y=1.20, x=0.5, xanchor="center"))
        st.plotly_chart(_splot(fig, height=300), width="stretch", config={"displayModeBar": False})

    c1, c2 = st.columns([1.05, 1.25], gap="medium")
    with c1:
        comp_rows = [[
            r.model + (" (city-level)" if r.is_selected else (" (agg best)" if getattr(r, "is_selected_aggregate", False) else "")),
            f"{r.city_day_mae:.2f}", f"{r.city_day_wape_pct:.2f}%", f"{r.total_day_wape_pct:.2f}%",
        ] for r in comp.itertuples()]
        st.markdown(
            "<div class='b-card'><div class='b-card-head'><h3 class='b-card-title'>Rolling-origin backtest comparison</h3>"
            "<span class='b-badge'>4 origins × 7d</span></div>"
            + clean_html_table(["Candidate model", "City-day MAE", "City-day WAPE", "Total-day WAPE"], comp_rows, right_align_cols={1, 2, 3})
            + f"<div class='num-label' style='margin-top:8px;'>{fmeta['interval_method']} {fmeta.get('model_selection_note', '')} Note: only 4 weekly backtest blocks are available, so extreme festive-shift tails may exceed empirical bands.</div></div>",
            unsafe_allow_html=True,
        )
    with c2:
        fs_rows = [[
            r.city, fmt_indian_num(float(r.forecast_orders_4wk), 0), f"{r.orders_per_sn_blended:.2f}",
            (fmt_inr(r.forecast_cm_post_blended_4wk, 0), "loss" if float(r.forecast_cm_post_blended_4wk) < 0 else "gain"),
            fmt_indian_num(float(r.ctrl_rs25_orders_4wk), 0),
            (fmt_inr(r.ctrl_rs25_cm_post_4wk, 0), "loss" if float(r.ctrl_rs25_cm_post_4wk) < 0 else "gain"),
        ] for r in fsum.itertuples()]
        st.markdown(
            "<div class='b-card'><div class='b-card-head'><h3 class='b-card-title'>Reconciled 4-week forecast by city</h3>"
            "<span class='b-badge'>Cities sum to total</span></div>"
            + clean_html_table(["City", "Blended ord", "Ord/S-N", "Blended CM", "₹25 ord", "₹25 CM"], fs_rows, right_align_cols={1, 2, 3, 4, 5})
            + "</div>",
            unsafe_allow_html=True,
        )


def render_simulator(data: dict) -> None:
    page_header("Simulator", "Phase 7 · Conditional business decision simulator")
    st.markdown(
        "<div class='pre-banner'><strong>Conditional scenario tool (never alters historical data):</strong> "
        "The experiment only tested ₹0 vs ₹25 night delivery fees. Any fee above ₹25 or reduced hub count holds demand/retention at the input you set — it is <strong>not</strong> a predicted elasticity curve.</div>",
        unsafe_allow_html=True,
    )

    baselines = data["sim_baselines"]
    ctrl_ss = data["be_city_ctrl"][data["be_city_ctrl"]["window"].str.startswith("Steady")].set_index("city")

    sc_top = st.columns([1.2, 1.4, 1.0])
    with sc_top[0]:
        sim_city = st.selectbox("City", ["ALL 4 CITIES", "Bengaluru", "Mumbai", "Hyderabad", "Gurugram"], index=1, key="sim_city")
    base = baselines[sim_city]
    max_hubs = int(base["n_stores"])
    default_ord = float(ctrl_ss.loc[sim_city, "scaled_deliv_per_store_night"])

    with sc_top[1]:
        scen_key = st.selectbox(
            "Refund accounting scenario",
            options=list(SCENARIO_META.keys()),
            format_func=lambda k: SCENARIO_META[k]["label"],
            index=1,
            key="sim_refund_scen",
        )
    with sc_top[2]:
        dur_wks = st.number_input("Duration (weeks)", min_value=1, max_value=52, value=4, step=1, key="sim_weeks")

    # Controls grid
    with st.container(border=True):
        card_header("Scenario assumptions", badge="All inputs validated")
        g1 = st.columns(4, gap="medium")
        fee = g1[0].number_input("Delivery fee (₹)", min_value=0.0, max_value=200.0, value=25.0, step=1.0, key=f"sim_fee_{sim_city}")
        ord_sn = g1[1].number_input("Orders / store-night", min_value=0.0, max_value=300.0, value=round(default_ord, 2), step=1.0, key=f"sim_ord_{sim_city}")
        hubs = g1[2].slider("Operating hubs", min_value=1, max_value=max_hubs, value=max_hubs, key=f"sim_hubs_{sim_city}")
        ret_pct = g1[3].slider("Demand retention (%)", min_value=0, max_value=150, value=100, step=5, key=f"sim_ret_{sim_city}")

        g2 = st.columns(4, gap="medium")
        gm_pct = g2[0].number_input("Goods margin (%)", min_value=0.0, max_value=60.0, value=22.0, step=0.5, key="sim_gm")
        rider = g2[1].number_input("Rider cost / order (₹)", min_value=0.0, max_value=200.0, value=58.0, step=1.0, key="sim_rider")
        pkg = g2[2].number_input("Packaging / order (₹)", min_value=0.0, max_value=50.0, value=7.0, step=0.5, key="sim_pkg")
        fixed = g2[3].number_input("Fixed store cost / night (₹)", min_value=0.0, max_value=10000.0, value=2300.0, step=100.0, key="sim_fixed")
        cancel_cost = st.checkbox("Cancelled orders still incur rider + packaging cost", value=False, key="sim_canc")

    # Compute reference (historical observed blended for this city & duration)
    hist_res = simulate_scenario(
        SimParams(
            city=sim_city, delivery_fee_inr=base["avg_fee_observed"], orders_per_store_night=base["obs_deliv_per_sn"],
            operating_hubs=max_hubs, refund_scenario=scen_key, duration_weeks=int(dur_wks),
        ),
        base,
    )
    sim_res = simulate_scenario(
        SimParams(
            city=sim_city, delivery_fee_inr=float(fee), orders_per_store_night=float(ord_sn),
            operating_hubs=int(hubs), demand_retention_pct=float(ret_pct), goods_margin_pct=float(gm_pct),
            rider_cost_inr=float(rider), packaging_cost_inr=float(pkg), fixed_cost_per_store_night_inr=float(fixed),
            refund_scenario=scen_key, cancel_incurs_cost=bool(cancel_cost), duration_weeks=int(dur_wks),
        ),
        base,
        reference_cm_post=hist_res["cm_post_total"],
    )

    if sim_res["hub_sla_warning"]:
        st.markdown("<div class='num-label' style='color:#B45309;margin:2px 0 8px 2px;'><strong>SLA warning:</strong> Consolidating hubs increases delivery distance. Dataset lacks coordinates to confirm 15-minute night delivery still holds.</div>", unsafe_allow_html=True)
    if sim_res["untested_fee_warning"]:
        st.markdown("<div class='num-label' style='color:#B45309;margin:2px 0 8px 2px;'><strong>Untested fee warning:</strong> Only ₹0 and ₹25 were randomised. Demand is held constant at your input — not a causal elasticity estimate.</div>", unsafe_allow_html=True)

    k = st.columns(4, gap="medium")
    with k[0]:
        small_kpi_card("Projected profit", fmt_inr(sim_res["cm_post_total"], 0), f"Δ vs historical: {fmt_inr(sim_res['delta_vs_reference_inr'], 0)}", badge=f"{dur_wks} wks", value_class="num-gain" if sim_res["cm_post_total"] >= 0 else "num-loss")
    with k[1]:
        cm_d = fmt_inr(sim_res["cm_post_per_deliv"], 2) if sim_res["cm_post_per_deliv"] is not None else "Undefined (0 orders)"
        small_kpi_card("CM / delivered order", cm_d, f"Pre-fixed: {fmt_inr(sim_res['cm_pre_per_deliv'], 2)}", badge="Per order")
    with k[2]:
        be_v = f"{sim_res['breakeven_orders_per_hub_night']:.1f}" if sim_res["breakeven_orders_per_hub_night"] is not None else "Infeasible"
        small_kpi_card("Break-even / hub-night", be_v, f"Simulated: {sim_res['deliv_per_hub_night']:.2f} ord/hub-night", badge="Target")
    with k[3]:
        be_f = fmt_inr(sim_res["breakeven_fee_inr"], 2) if sim_res["breakeven_fee_inr"] is not None else "Undefined"
        small_kpi_card("Break-even fee", be_f, f"Fixed cost: {fmt_inr(sim_res['fixed_costs'], 0)}", badge="Conditional")

    # 5-preset comparison table & chart
    presets = build_preset_comparison(sim_city, base, default_ord, duration_weeks=int(dur_wks), refund_scenario=scen_key)
    p_rows = [[
        r.scenario_label, fmt_indian_num(float(r.delivered_orders), 0),
        fmt_inr(r.net_revenue, 0), fmt_inr(r.variable_costs, 0), fmt_inr(r.fixed_costs, 0),
        (fmt_inr(r.cm_post_total, 0), "gain" if float(r.cm_post_total) >= 0 else "loss"),
        (fmt_inr(r.delta_vs_reference_inr, 0), "gain" if float(r.delta_vs_reference_inr) >= 0 else "loss"),
    ] for r in presets.itertuples()]
    st.markdown(
        f"<div class='b-card'><div class='b-card-head'><h3 class='b-card-title'>Standard scenario comparison · {sim_city} ({dur_wks} wks)</h3>"
        "<span class='b-badge'>Reference = Historical</span></div>"
        + clean_html_table(["Scenario", "Delivered ord", "Net revenue", "Variable cost", "Fixed cost", "Profit after cost", "Δ vs Historical"], p_rows, right_align_cols={1, 2, 3, 4, 5, 6})
        + "</div>",
        unsafe_allow_html=True,
    )

    with st.container(border=True):
        card_header("Scenario profit comparison", badge=f"{sim_city} · {dur_wks} wks")
        fig = go.Figure(go.Bar(
            x=presets["scenario_label"].tolist(),
            y=presets["cm_post_total"].tolist(),
            marker_color=[GREEN if v >= 0 else LOSS_RED for v in presets["cm_post_total"]],
            text=[fmt_inr(v, 0) for v in presets["cm_post_total"]],
            textposition="outside",
        ))
        fig.add_hline(y=0, line_color="#94A3B8", line_width=1)
        apply_indian_rupee_ticks(fig, "y", float(presets["cm_post_total"].min()) * 1.15, float(presets["cm_post_total"].max()) * 1.2)
        st.plotly_chart(_splot(fig, height=260), width="stretch", config={"displayModeBar": False})


def render_ai_analyst(data: dict) -> None:
    page_header("Ask the Data", "Bonus 3 · Grounded read-only DuckDB analytical assistant")
    provider, mode_label = get_llm_provider()
    st.markdown(
        f"<div class='num-label' style='margin:0 2px 10px 2px;'><strong>Mode:</strong> {mode_label}. "
        "Every numerical answer is executed read-only against AST-validated DuckDB tables (external access disabled, locked config, timeout &amp; 200-row cap, no raw PII). "
        "If <code>OPENAI_API_KEY</code> or <code>GEMINI_API_KEY</code> is set in environment/secrets, the provider-agnostic LLM adapter handles routing and grounded explanation.</div>",
        unsafe_allow_html=True,
    )

    if "ai_history" not in st.session_state:
        st.session_state["ai_history"] = []

    ai_top = st.columns([2.2, 1.0])
    with ai_top[0]:
        ai_scen = st.selectbox(
            "Accounting scenario for financial questions (Q6, Q7, overview, break-even)",
            options=list(SCENARIO_META.keys()),
            format_func=lambda k: SCENARIO_META[k]["label"],
            index=1,
            key="ai_accounting_scen",
        )
    with ai_top[1]:
        st.markdown("<div style='height:28px;'></div>", unsafe_allow_html=True)
        if st.button("Clear conversation", key="ai_clear_hist", width="stretch"):
            st.session_state["ai_history"] = []
            st.session_state.pop("ai_last_resp", None)
            st.session_state.pop("ai_last_key", None)

    starters = [
        "How many delivered orders after cleaning?",
        "Compare accounting scenarios A, B, and C",
        "Which city breaks even at Rs 25 fee?",
        "What happened to the novelty lift by Week 8?",
        "Do night customers order more during the daytime?",
        "What is the 4-week night demand forecast?",
    ]
    st.markdown("<div class='filter-label'>Starter questions</div>", unsafe_allow_html=True)
    scols = st.columns(3, gap="small")
    for idx, sq in enumerate(starters):
        if scols[idx % 3].button(sq, key=f"ai_star_{idx}", width="stretch"):
            st.session_state["ai_query_input"] = sq

    q = st.text_input(
        "Ask a question or enter a read-only SELECT query",
        value=st.session_state.get("ai_query_input", starters[0]),
        key="ai_query_input",
    )
    run_btn = st.button("Run Grounded Query", key="ai_run_btn")

    run_key = f"{q}||{ai_scen}"
    if q and (run_btn or "ai_last_resp" not in st.session_state or st.session_state.get("ai_last_key") != run_key):
        resp_new = answer_question(q, accounting_scenario=ai_scen, history=st.session_state["ai_history"])
        st.session_state["ai_last_resp"] = resp_new
        st.session_state["ai_last_key"] = run_key
        st.session_state["ai_history"] = (st.session_state["ai_history"] + [{"question": q, "answer": resp_new["answer"][:200]}])[-6:]

    resp = st.session_state.get("ai_last_resp")
    if resp:
        badge_txt = {"ok": "Verified", "blocked": "Security blocked", "insufficient_data": "Insufficient data"}.get(resp["status"], resp["status"])
        mode_tag = "Live AI" if resp.get("llm_verified") else ("Verified local analytics" if resp["status"] == "ok" else badge_txt)
        st.markdown(
            f"<div class='b-card'>"
            f"<div class='b-card-head'><h3 class='b-card-title'>Grounded Answer</h3><span class='b-badge'>{badge_txt} · {mode_tag} · {resp['latency_ms']:.1f} ms</span></div>"
            f"<div style='font-size:1.02rem;color:#0F172A;line-height:1.5;margin-bottom:8px;'><strong>{resp['answer']}</strong></div>"
            + (f"<div class='num-label' style='margin-bottom:4px;'><strong>Business interpretation:</strong> {resp['interpretation']}</div>" if resp.get("interpretation") else "")
            + f"<div class='num-label'><strong>Date range:</strong> {resp['date_range']} &nbsp;·&nbsp; <strong>Source:</strong> <code>{resp['source'] or 'Guardrail'}</code> &nbsp;·&nbsp; <strong>Scenario:</strong> {resp['accounting_scenario']}</div>"
            + (f"<div class='num-label' style='margin-top:4px;color:#B45309;'><strong>Uncertainty / Limits:</strong> {resp['uncertainty']} {resp['limitations']}</div>" if (resp.get("uncertainty") or resp.get("limitations")) else "")
            + "</div>",
            unsafe_allow_html=True,
        )

        # Auto-generated chart for supported answer types
        df = resp.get("df")
        if df is not None and not df.empty:
            ck = resp.get("chart_kind")
            if ck == "bar_scenario":
                with st.container(border=True):
                    card_header("Night profit after fixed store cost (Scenarios A / B / C)", badge="Verified")
                    fig = go.Figure(go.Bar(x=df["short_label"], y=df["night_cm_post_total"], marker_color=LOSS_RED, text=[fmt_inr(v, 0) for v in df["night_cm_post_total"]], textposition="outside"))
                    apply_indian_rupee_ticks(fig, "y", float(df["night_cm_post_total"].min()) * 1.18, 0.0)
                    st.plotly_chart(_splot(fig, height=230), width="stretch", config={"displayModeBar": False})
            elif ck == "bar_city_be":
                with st.container(border=True):
                    card_header("Projected W5–W8 profit at ₹25 fee", badge="Conditional")
                    fig = go.Figure(go.Bar(x=df["city"], y=df["projected_cm_post_total_inr"], marker_color=[GREEN if b else LOSS_RED for b in df["breaks_even_at_rs25"]], text=[fmt_inr(v, 0) for v in df["projected_cm_post_total_inr"]], textposition="outside"))
                    fig.add_hline(y=0, line_color="#94A3B8", line_width=1)
                    apply_indian_rupee_ticks(fig, "y", float(df["projected_cm_post_total_inr"].min()) * 1.18, float(df["projected_cm_post_total_inr"].max()) * 1.35)
                    st.plotly_chart(_splot(fig, height=230), width="stretch", config={"displayModeBar": False})
            elif ck == "line_novelty":
                with st.container(border=True):
                    card_header("Weekly free-delivery night order lift (%)", badge="Decay to 0% by W8")
                    fig = go.Figure(go.Scatter(x=[f"W{int(w)}" for w in df["exp_week"]], y=df["lift_pct"], mode="lines+markers", line=dict(color=PINK, width=2.4)))
                    fig.add_hline(y=0, line_color="#94A3B8", line_width=1)
                    st.plotly_chart(_splot(fig, height=220), width="stretch", config={"displayModeBar": False})
            elif ck == "bar_forecast":
                sub_f = df[df["city"] != "ALL 4 CITIES"]
                with st.container(border=True):
                    card_header("4-week model forecast: delivered night orders", badge="Model estimate")
                    fig = go.Figure(go.Bar(x=sub_f["city"], y=sub_f["forecast_orders_4wk"], marker_color=BLUE_A, text=[fmt_indian_num(v, 0) for v in sub_f["forecast_orders_4wk"]], textposition="outside"))
                    st.plotly_chart(_splot(fig, height=220), width="stretch", config={"displayModeBar": False})

            st.dataframe(df, width="stretch", hide_index=True)

        if resp.get("sql"):
            with st.expander("View validated DuckDB SQL", expanded=False):
                st.code(resp["sql"], language="sql")

    # Evaluation scorecard
    ev_sum = data["b3_meta"]
    ev_df = data["b3_eval"]
    with st.expander(f"AI evaluation scorecard ({ev_sum['passed']}/{ev_sum['total_questions']} passed — {ev_sum['pass_rate_pct']:.1f}%)", expanded=False):
        ek = st.columns(4, gap="small")
        ek[0].metric("Pass rate", f"{ev_sum['pass_rate_pct']:.1f}%")
        ek[1].metric("SQL validity", f"{ev_sum['sql_validity_pct']:.1f}%")
        ek[2].metric("Security block rate", f"{ev_sum['security_block_rate_pct']:.1f}%")
        ek[3].metric("Median latency", f"{ev_sum['median_latency_ms']:.1f} ms")
        st.dataframe(ev_df, width="stretch", hide_index=True)
