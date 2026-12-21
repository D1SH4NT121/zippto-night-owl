"""Reusable card and chart helper functions for the Zippto Night Owl dashboard.

Every helper keeps presentation separate from business calculations (numbers come straight
from the precomputed pipeline outputs in data/app/).
"""
from __future__ import annotations

import base64
import math
from pathlib import Path
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.dashboard_metrics import fmt_indian_num, fmt_inr

BLUE_A = "#1663F6"
BLUE_B = "#2318C7"
GREEN = "#16A34A"
PINK = "#F72585"
LOSS_RED = "#DC2626"
MUTED = "#6B7280"
DARK = "#0F172A"


def load_css() -> None:
    """Inject the single stylesheet (app/styles.css) into the Streamlit page."""
    css_path = Path(__file__).resolve().parent / "styles.css"
    st.markdown(f"<style>{css_path.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)


def brand_lockup() -> str:
    """Return HTML for the Zippto Night Owl bespoke emblem and refined two-weight wordmark."""
    logo_path = Path(__file__).resolve().parent / "assets" / "zippto_logo.png"
    b64 = base64.b64encode(logo_path.read_bytes()).decode("ascii")
    return (
        "<div class='brand-wrap'>"
        f"<img class='brand-logo-img' src='data:image/png;base64,{b64}' alt='Zippto Night Owl' />"
        "<span class='brand-text'><span class='brand-strong'>Zippto</span>"
        "<span class='brand-light'>Night Owl</span></span>"
        "</div>"
    )


def page_header(title: str, scope_label: str) -> None:
    """Render the clean page heading with a right-aligned scope pill."""
    st.markdown(
        f"<div class='page-title-row'>"
        f"<h1 class='page-title'>{title}</h1>"
        f"<span class='scope-pill'>{scope_label}</span>"
        f"</div>",
        unsafe_allow_html=True,
    )


def card_header(title: str, badge: str | None = None) -> None:
    """Render an 18px card title with an optional small grey scope badge."""
    badge_html = f"<span class='b-badge'>{badge}</span>" if badge else ""
    st.markdown(
        f"<div class='b-card-head'><h3 class='b-card-title'>{title}</h3>{badge_html}</div>",
        unsafe_allow_html=True,
    )


def small_kpi_card(title: str, value: str, note: str, badge: str = "Filtered", value_class: str = "") -> None:
    """Render a minimal Bento KPI card with a large thin number and small grey note."""
    badge_html = f"<span class='b-badge'>{badge}</span>" if badge else ""
    st.markdown(
        f"<div class='b-card b-card-tight'>"
        f"<div class='b-card-head'><h3 class='b-card-title'>{title}</h3>{badge_html}</div>"
        f"<div class='med-num {value_class}'>{value}</div>"
        f"<div class='num-label'>{note}</div>"
        f"</div>",
        unsafe_allow_html=True,
    )


def _svg_arc_path(cx: float, cy: float, r: float, start_deg: float, end_deg: float) -> str:
    """Return an SVG arc path moving clockwise from start_deg to end_deg (standard math angles, +y down)."""
    s = math.radians(start_deg)
    e = math.radians(end_deg)
    x1, y1 = cx + r * math.cos(s), cy + r * math.sin(s)
    x2, y2 = cx + r * math.cos(e), cy + r * math.sin(e)
    large = 1 if (end_deg - start_deg) > 180.0 else 0
    return f"M {x1:.2f} {y1:.2f} A {r:.2f} {r:.2f} 0 {large} 1 {x2:.2f} {y2:.2f}"


def city_progress_card(gross_gmv: float, net_gmv: float, city_totals: pd.DataFrame) -> None:
    """Render Gross GMV by city as a semicircle arc chart with dotted leader legend (in crores)."""
    arc_colors = ["#2563EB", "#16A34A", "#F59E0B", "#94A3B8"]
    sorted_cities = city_totals.sort_values("gross_gmv", ascending=False).reset_index(drop=True)
    total_val = float(sorted_cities["gross_gmv"].sum()) if not sorted_cities.empty else 0.0

    # Background horseshoe track (145 deg -> 395 deg = 250 deg sweep around the top)
    cx, cy, r = 100.0, 98.0, 74.0
    sweep_start, sweep_total = 145.0, 250.0
    svg_parts = [
        f"<path d='{_svg_arc_path(cx, cy, r, sweep_start, sweep_start + sweep_total)}' "
        f"fill='none' stroke='#EEF2F6' stroke-width='17' stroke-linecap='round' />"
    ]

    leg_rows = []
    positive = sorted_cities[sorted_cities["gross_gmv"] > 0].reset_index(drop=True)
    k = len(positive)
    if k > 0 and total_val > 0:
        # Leave small visible gaps between rounded-cap segments when >1 city is shown
        gap_deg = 17.0 if k > 1 else 0.0
        usable_deg = max(10.0, sweep_total - gap_deg * (k - 1))
        cursor = sweep_start
        for i, row in positive.iterrows():
            val = float(row["gross_gmv"])
            share = val / total_val
            seg_deg = share * usable_deg
            col = arc_colors[i % len(arc_colors)]
            end_deg = cursor + max(seg_deg, 1.5)
            svg_parts.append(
                f"<path d='{_svg_arc_path(cx, cy, r, cursor, min(end_deg, sweep_start + sweep_total))}' "
                f"fill='none' stroke='{col}' stroke-width='17' stroke-linecap='round'>"
                f"<title>{row['city']}: {fmt_inr(val, 0)} ({share*100:.1f}%)</title></path>"
            )
            cursor += seg_deg + gap_deg

    # Legend always shows sorted cities in crores (e.g., ₹6.07 Cr)
    for i, row in sorted_cities.iterrows():
        col = arc_colors[i % len(arc_colors)]
        val_cr = float(row["gross_gmv"]) / 1e7
        leg_rows.append(
            f"<div class='arc-leg-row'>"
            f"<span class='arc-dot' style='background:{col};'></span>"
            f"<span class='arc-name'>{row['city']}</span>"
            f"<span class='arc-leader'></span>"
            f"<span class='arc-val'>₹{val_cr:.2f} Cr</span>"
            f"</div>"
        )

    total_cr_str = f"₹{gross_gmv / 1e7:.2f} Cr"
    if not leg_rows:
        leg_html = "<div class='num-label'>No city data matches these filters.</div>"
    else:
        leg_html = "".join(leg_rows)

    html = (
        f"<div class='b-card' style='min-height:362px;'>"
        f"<div class='b-card-head'><h3 class='b-card-title'>Gross GMV by city</h3><span class='b-badge'>Filtered</span></div>"
        f"<div class='arc-inner'>"
        f"  <div class='arc-svg-wrap'>"
        f"    <svg viewBox='0 0 200 170' width='100%' role='img' aria-label='Gross GMV by city arc chart'>{''.join(svg_parts)}</svg>"
        f"    <div class='arc-center'>"
        f"      <div class='arc-total'>{total_cr_str}</div>"
        f"      <div class='arc-sub'>Total Gross GMV</div>"
        f"    </div>"
        f"  </div>"
        f"  <div class='arc-legend'>{leg_html}</div>"
        f"</div>"
        f"<div class='num-label' style='margin-top:12px;'>Exact: {fmt_inr(gross_gmv, 0)} &nbsp;·&nbsp; Net after refunds: {fmt_inr(net_gmv, 0)} (excludes cancelled)</div>"
        f"</div>"
    )
    st.markdown(html, unsafe_allow_html=True)


def fee_test_trend_chart(novelty: pd.DataFrame, selected_week: int = 8) -> go.Figure:
    """Build a straight-line fee test trend chart (W1–W8) styled after 'New Request Trend'.

    Shows real weekly night delivered orders per assigned customer for:
      - Free delivery (₹0): blue (#1663F6)
      - Paid ₹25 (control): green (#16A34A)
    Includes right-end name pills, a dashed vertical marker with triangles at selected_week,
    and a dark callout pill displaying both values and lift %.
    """
    df = novelty.sort_values("exp_week").reset_index(drop=True)
    x = df["exp_week"].astype(int).tolist()
    y_free = df["night_orders_t"].astype(float).tolist()
    y_paid = df["night_orders_c"].astype(float).tolist()
    lifts = df["night_orders_rel_pct"].astype(float).tolist()

    sel_idx = x.index(selected_week) if selected_week in x else len(x) - 1
    sx = x[sel_idx]
    sy_free = y_free[sel_idx]
    sy_paid = y_paid[sel_idx]
    slift = lifts[sel_idx]
    sy_top = max(sy_free, sy_paid)

    y_min, y_max = 0.068, 0.122
    fig = go.Figure()

    # Vertical dashed marker at selected week with top & bottom triangles
    fig.add_shape(
        type="line", x0=sx, x1=sx, y0=y_min + 0.002, y1=y_max - 0.002,
        line=dict(color="#111827", width=1.4, dash="dot"),
        layer="below",
    )
    fig.add_trace(go.Scatter(
        x=[sx, sx], y=[y_max - 0.002, y_min + 0.002],
        mode="markers",
        marker=dict(symbol=["triangle-down", "triangle-up"], color="#111827", size=8),
        hoverinfo="skip", showlegend=False,
    ))

    # Straight lines between real data points (NO smoothing)
    custom = list(zip(y_free, y_paid, lifts, df["week_start"].tolist()))
    fig.add_trace(go.Scatter(
        x=x, y=y_free,
        mode="lines+markers",
        name="Free delivery",
        line=dict(color=BLUE_A, width=2.6, shape="linear"),
        marker=dict(size=5.5, color=BLUE_A),
        customdata=custom,
        hovertemplate=(
            "<b>W%{x} (%{customdata[3]})</b><br>"
            "Free delivery: %{customdata[0]:.4f}<br>"
            "Paid ₹25: %{customdata[1]:.4f}<br>"
            "Lift: %{customdata[2]:+.2f}%<extra></extra>"
        ),
        showlegend=False,
    ))
    fig.add_trace(go.Scatter(
        x=x, y=y_paid,
        mode="lines+markers",
        name="Paid ₹25",
        line=dict(color=GREEN, width=2.6, shape="linear"),
        marker=dict(size=5.5, color=GREEN),
        customdata=custom,
        hovertemplate=(
            "<b>W%{x} (%{customdata[3]})</b><br>"
            "Free delivery: %{customdata[0]:.4f}<br>"
            "Paid ₹25: %{customdata[1]:.4f}<br>"
            "Lift: %{customdata[2]:+.2f}%<extra></extra>"
        ),
        showlegend=False,
    ))

    # Highlight selected-week points (white fill + colored ring)
    fig.add_trace(go.Scatter(
        x=[sx], y=[sy_free], mode="markers",
        marker=dict(size=10.5, color="#FFFFFF", line=dict(color=BLUE_A, width=2.8)),
        hoverinfo="skip", showlegend=False,
    ))
    fig.add_trace(go.Scatter(
        x=[sx], y=[sy_paid], mode="markers",
        marker=dict(size=10.5, color="#FFFFFF", line=dict(color=GREEN, width=2.8)),
        hoverinfo="skip", showlegend=False,
    ))

    # Thin leader lines from W8 real endpoints to vertically separated name pills (prevents overlap!)
    end_x = 8.0
    pill_x = 8.28
    pill_free_y = 0.0955
    pill_paid_y = 0.0755
    fig.add_shape(type="line", x0=end_x, x1=pill_x - 0.04, y0=y_free[-1], y1=pill_free_y, line=dict(color="#93C5FD", width=1.2, dash="dot"))
    fig.add_shape(type="line", x0=end_x, x1=pill_x - 0.04, y0=y_paid[-1], y1=pill_paid_y, line=dict(color="#86EFAC", width=1.2, dash="dot"))

    fig.add_annotation(
        x=pill_x, y=pill_free_y, xref="x", yref="y", xanchor="left", yanchor="middle",
        text=" Free delivery ", showarrow=False,
        font=dict(color="#FFFFFF", size=9.8, family="Geist, Inter, sans-serif"),
        bgcolor=BLUE_A, bordercolor=BLUE_A, borderwidth=1, borderpad=3.5,
    )
    fig.add_annotation(
        x=pill_x, y=pill_paid_y, xref="x", yref="y", xanchor="left", yanchor="middle",
        text=" Paid ₹25 ", showarrow=False,
        font=dict(color="#FFFFFF", size=9.8, family="Geist, Inter, sans-serif"),
        bgcolor=GREEN, bordercolor=GREEN, borderwidth=1, borderpad=3.5,
    )

    # Dark pill tooltip for the selected week (compact 2-line pill avoids colliding with lines on narrow screens)
    tip_x = sx + 0.12 if sx <= 2 else (sx - 0.18 if sx >= 6 else sx)
    tip_xanchor = "left" if sx <= 2 else ("right" if sx >= 6 else "center")
    tip_y = max(sy_top + 0.011, 0.107) if sx >= 5 else min(sy_top + 0.008, y_max - 0.009)
    lift_color = "#4ADE80" if slift > 0 else "#F87171"
    fig.add_annotation(
        x=tip_x, y=tip_y, xref="x", yref="y", xanchor=tip_xanchor, yanchor="middle",
        text=f"<b>W{sx}</b>  ·  <span style='color:{lift_color};'><b>{slift:+.2f}%</b></span><br>Free {sy_free:.4f}  |  Paid {sy_paid:.4f}",
        showarrow=False, align="left",
        font=dict(color="#FFFFFF", size=10.0, family="Geist, Inter, sans-serif"),
        bgcolor="#111827", bordercolor="#111827", borderwidth=1, borderpad=5,
    )

    fig.update_layout(
        height=272,
        margin=dict(l=8, r=14, t=12, b=28),
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
        font=dict(family="Geist, Inter, sans-serif", color=DARK, size=11),
        xaxis=dict(
            range=[0.55, 11.2],
            tickmode="array",
            tickvals=x,
            ticktext=[f"W{w}" for w in x],
            showgrid=False,
            zeroline=False,
            tickfont=dict(color=MUTED, size=11),
            fixedrange=True,
        ),
        yaxis=dict(
            range=[y_min, y_max],
            tickformat=".3f",
            gridcolor="rgba(15,23,42,0.06)",
            zeroline=False,
            tickfont=dict(color=MUTED, size=10.5),
            fixedrange=True,
        ),
        hovermode="x",
        hoverlabel=dict(bgcolor="#111827", bordercolor="#111827", font=dict(color="#FFFFFF", size=11.5)),
    )
    return fig


def night_waterfall_chart(wf: pd.DataFrame) -> go.Figure:
    """Build a Payments-style striped blue waterfall chart for night margin per order."""
    # Compute floating bar base and height for each step
    bases: list[float] = []
    heights: list[float] = []
    colors_fill: list[str] = []
    pattern_fg: list[str] = []
    top_labels: list[str] = []
    hover_texts: list[str] = []

    running = 0.0
    for r in wf.itertuples():
        val = float(r.value)
        kind = str(r.kind)
        if kind == "plus":
            bases.append(running)
            heights.append(val)
            colors_fill.append(BLUE_A)
            pattern_fg.append("rgba(255,255,255,0.45)")
            running += val
            top_labels.append(f"+{fmt_inr(val, 2)}")
            hover_texts.append(f"<b>{r.step}</b><br>Change: +{fmt_inr(val, 2)}<br>Running total: {fmt_inr(running, 2)}")
        elif kind == "minus":
            bases.append(running + val)
            heights.append(abs(val))
            colors_fill.append("#4F86F7" if r.step != "Store cost" else BLUE_B)
            pattern_fg.append("rgba(255,255,255,0.40)")
            running += val
            top_labels.append(f"{fmt_inr(val, 2)}")
            hover_texts.append(f"<b>{r.step}</b><br>Change: {fmt_inr(val, 2)}<br>Running total: {fmt_inr(running, 2)}")
        elif kind == "subtotal":
            bases.append(0.0)
            heights.append(val)
            colors_fill.append(BLUE_B)
            pattern_fg.append("rgba(255,255,255,0.22)")
            running = val
            top_labels.append(f"+{fmt_inr(val, 2)}")
            hover_texts.append(f"<b>{r.step}</b><br>Subtotal: +{fmt_inr(val, 2)} per delivered order")
        else:  # final margin (red only because it is a loss)
            bases.append(min(0.0, val))
            heights.append(abs(val))
            colors_fill.append(LOSS_RED if val < 0 else GREEN)
            pattern_fg.append("rgba(255,255,255,0.22)")
            top_labels.append(fmt_inr(val, 2))
            hover_texts.append(f"<b>{r.step}</b><br>Final margin: {fmt_inr(val, 2)} per delivered order")

    fig = go.Figure()
    stripe_fg = {
        BLUE_A: "#4F8BF9",
        "#4F86F7": "#81B0FF",
        BLUE_B: "#5B54E6",
        LOSS_RED: "#EF6B6B",
        GREEN: "#4ADE80",
    }
    for i, r in enumerate(wf.itertuples()):
        bar_col = colors_fill[i]
        fig.add_trace(go.Bar(
            x=[r.step],
            y=[heights[i]],
            base=[bases[i]],
            width=0.66,
            marker=dict(
                color=bar_col,
                pattern=dict(
                    shape="/",
                    bgcolor=bar_col,
                    fgcolor=stripe_fg.get(bar_col, "#93C5FD"),
                    solidity=0.34,
                    size=10,
                ),
                line=dict(color=bar_col, width=1.0),
            ),
            text=[top_labels[i]],
            textposition="outside",
            textfont=dict(color=LOSS_RED if (r.kind == "final" and r.value < 0) else DARK, size=11.5),
            hovertemplate=hover_texts[i] + "<extra></extra>",
            showlegend=False,
        ))

    fig.add_hline(y=0, line_color="#94A3B8", line_width=1)
    fig.update_layout(
        barmode="overlay",
        height=280,
        margin=dict(l=8, r=8, t=28, b=24),
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
        font=dict(family="Geist, Inter, sans-serif", color=DARK, size=11.5),
        yaxis=dict(
            title="",
            range=[-42, 134],
            tickprefix="₹",
            gridcolor="rgba(15,23,42,0.06)",
            zeroline=False,
            fixedrange=True,
        ),
        xaxis=dict(title="", tickfont=dict(size=11), fixedrange=True),
        hoverlabel=dict(bgcolor="#FFFFFF", bordercolor="rgba(15,23,42,0.12)", font=dict(color=DARK, size=12)),
    )
    return fig


def pink_stepped_lift_chart(novelty: pd.DataFrame, height: int = 196) -> go.Figure:
    """Build a pink stepped area chart matching the reference Retention tile."""
    weeks = [f"W{int(w)}" for w in novelty["exp_week"]]
    vals = novelty["night_orders_rel_pct"].tolist()
    peak_idx = int(np.argmax(vals))

    fig = go.Figure()
    # Soft vertical pink guide bars underneath stepped line
    fig.add_trace(go.Bar(
        x=weeks, y=vals,
        width=0.35,
        marker=dict(color="rgba(247, 37, 133, 0.14)", line=dict(width=0)),
        hoverinfo="skip",
        showlegend=False,
    ))
    # Crisp stepped pink line
    fig.add_trace(go.Scatter(
        x=weeks, y=vals,
        mode="lines",
        line=dict(color=PINK, width=2.4, shape="hv"),
        fill="tozeroy",
        fillcolor="rgba(247, 37, 133, 0.08)",
        hovertemplate="<b>%{x} after launch</b><br>Night order lift: %{y:+.2f}%<extra></extra>",
        showlegend=False,
    ))
    # Peak marker dot
    fig.add_trace(go.Scatter(
        x=[weeks[peak_idx]], y=[vals[peak_idx]],
        mode="markers+text",
        marker=dict(color=PINK, size=8, line=dict(color="#FFFFFF", width=1.5)),
        text=[f"{vals[peak_idx]:+.1f}%"],
        textposition="top center",
        textfont=dict(color=DARK, size=11),
        hoverinfo="skip",
        showlegend=False,
    ))
    fig.add_hline(y=0, line_color="#CBD5E1", line_width=1)
    fig.update_layout(
        height=height,
        margin=dict(l=4, r=4, t=22, b=18),
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
        font=dict(family="Geist, Inter, sans-serif", color=MUTED, size=10.5),
        yaxis=dict(visible=False, range=[-8, 49], fixedrange=True),
        xaxis=dict(title="", showgrid=False, tickfont=dict(color=MUTED, size=10.5), fixedrange=True),
        hoverlabel=dict(bgcolor="#FFFFFF", bordercolor="rgba(15,23,42,0.12)", font=dict(color=DARK, size=12)),
    )
    return fig


def hour_dot_chart(hourly: pd.DataFrame, max_dots: int = 6) -> tuple[go.Figure, str]:
    """Build a green dot-matrix chart by IST hour matching the reference Transactions card."""
    if hourly.empty:
        return go.Figure(), "—"
    h = hourly.sort_values("order_hour_ist").copy()
    max_ord = float(h["delivered_orders"].max())
    peak_row = h.loc[h["delivered_orders"].idxmax()]
    peak_label = f"{int(peak_row['order_hour_ist']):02d}:00 IST"

    xs, ys, colors, sizes, hovers = [], [], [], [], []
    for r in h.itertuples():
        n_dots = max(1, int(round((float(r.delivered_orders) / max_ord) * max_dots))) if max_ord > 0 else 0
        is_peak = int(r.order_hour_ist) == int(peak_row["order_hour_ist"])
        for d in range(1, n_dots + 1):
            xs.append(f"{int(r.order_hour_ist):02d}")
            ys.append(d)
            colors.append(GREEN if is_peak else "rgba(22, 163, 74, 0.42)")
            sizes.append(7.5 if is_peak else 6.8)
            hovers.append(f"<b>{int(r.order_hour_ist):02d}:00 IST</b><br>Delivered: {fmt_indian_num(int(r.delivered_orders))}")

    fig = go.Figure(go.Scatter(
        x=xs, y=ys, mode="markers",
        marker=dict(color=colors, size=sizes),
        hovertemplate="%{customdata}<extra></extra>",
        customdata=hovers,
        showlegend=False,
    ))
    fig.update_layout(
        height=112,
        margin=dict(l=2, r=2, t=6, b=18),
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
        font=dict(family="Geist, Inter, sans-serif", color=MUTED, size=9.5),
        xaxis=dict(type="category", showgrid=False, tickfont=dict(size=8.5, color=MUTED), tickangle=0, fixedrange=True),
        yaxis=dict(visible=False, range=[0.3, max_dots + 0.8], fixedrange=True),
        hoverlabel=dict(bgcolor="#FFFFFF", bordercolor="rgba(15,23,42,0.12)", font=dict(color=DARK, size=11.5)),
    )
    return fig, peak_label


def insight_card_html(value: str, unit_label: str, sentence: str) -> str:
    """Return HTML for the gradient insight card (paired with a real working Streamlit button below)."""
    return (
        "<div class='insight-card'>"
        "<div>"
        "<span class='insight-pill'>Key Insight</span>"
        f"<div class='insight-num'>{value}</div>"
        f"<div class='insight-unit'>{unit_label}</div>"
        f"<div class='insight-copy'>{sentence}</div>"
        "</div>"
        "</div>"
    )


def note_rows_card(title: str, items: list[str], dot_color: str = BLUE_A) -> None:
    """Render a card containing short, scannable bullet rows."""
    rows = "".join(
        f"<div class='note-row'><span class='dot-marker' style='background:{dot_color};'></span><span>{txt}</span></div>"
        for txt in items
    )
    st.markdown(
        f"<div class='b-card'><div class='b-card-head'><h3 class='b-card-title'>{title}</h3></div>{rows}</div>",
        unsafe_allow_html=True,
    )


def city_status_meta(city: str) -> tuple[str, str]:
    """Return exact approved status pill text and CSS modifier class for each city."""
    return {
        "Bengaluru": ("Keep, check refunds", "pill-keep"),
        "Mumbai": ("4-week trial", "pill-trial"),
        "Hyderabad": ("Pause", "pill-pause"),
        "Gurugram": ("Pause", "pill-pause"),
    }.get(city, ("—", "pill-pause"))


def city_gauge_card(city: str, projected: float, breakeven: float, scale_max: float = 50.0) -> None:
    """Render an 'Engine Load'-style semicircle gauge for projected night orders vs break-even."""
    pill_text, pill_cls = city_status_meta(city)
    stroke_col = GREEN if city == "Bengaluru" else ("#D97706" if city == "Mumbai" else LOSS_RED)

    # Semicircle from 180 deg (left) -> 360 deg (right)
    cx, cy, r = 100.0, 96.0, 74.0
    p_angle = 180.0 + min(max(projected / scale_max, 0.0), 1.0) * 180.0
    be_angle = 180.0 + min(max(breakeven / scale_max, 0.0), 1.0) * 180.0

    # Break-even tick line perpendicular to the arc
    be_rad = math.radians(be_angle)
    x_in, y_in = cx + (r - 12.5) * math.cos(be_rad), cy + (r - 12.5) * math.sin(be_rad)
    x_out, y_out = cx + (r + 12.5) * math.cos(be_rad), cy + (r + 12.5) * math.sin(be_rad)

    track = _svg_arc_path(cx, cy, r, 180.0, 360.0)
    fill = _svg_arc_path(cx, cy, r, 180.0, max(p_angle, 181.5))

    svg = (
        f"<svg viewBox='0 0 200 112' width='100%' role='img' aria-label='{city} gauge'>"
        f"<path d='{track}' fill='none' stroke='#EEF2F6' stroke-width='15' stroke-linecap='round' />"
        f"<path d='{fill}' fill='none' stroke='{stroke_col}' stroke-width='15' stroke-linecap='round' />"
        f"<line x1='{x_in:.2f}' y1='{y_in:.2f}' x2='{x_out:.2f}' y2='{y_out:.2f}' "
        f"stroke='#0F172A' stroke-width='2.6' stroke-linecap='round' />"
        f"</svg>"
    )
    gap = projected - breakeven
    st.markdown(
        f"<div class='gauge-card'>"
        f"  <div class='gauge-top'><span class='gauge-city'>{city}</span></div>"
        f"  <div class='gauge-sub'>Projected, weeks 5-8, fixed</div>"
        f"  <div class='gauge-svg-wrap'>{svg}"
        f"    <div class='gauge-center'>"
        f"      <div class='gauge-val'>{projected:.2f}</div>"
        f"      <div class='gauge-unit'>orders / store-night</div>"
        f"    </div>"
        f"  </div>"
        f"  <div class='gauge-be-note'>Break-even marker: <strong>{breakeven:.1f}</strong> ({gap:+.2f})</div>"
        f"  <span class='status-pill {pill_cls}'>{pill_text}</span>"
        f"</div>",
        unsafe_allow_html=True,
    )


def soft_orders_table(headers: list[str], rows: list[list], right_align_cols: set[int] | None = None) -> str:
    """Return an 'Orders'-style floating soft-row HTML table supporting status pills."""
    right_align_cols = right_align_cols or set()
    ths = "".join(f"<th class='{'num' if i in right_align_cols else ''}'>{h}</th>" for i, h in enumerate(headers))
    trs = []
    for row in rows:
        tds = []
        for i, cell in enumerate(row):
            cls = "num" if i in right_align_cols else ""
            if isinstance(cell, tuple):
                txt, extra_cls = cell
                tds.append(f"<td class='{cls} {extra_cls}'>{txt}</td>")
            else:
                tds.append(f"<td class='{cls}'>{cell}</td>")
        trs.append("<tr>" + "".join(tds) + "</tr>")
    return f"<div class='soft-table-wrap'><table class='soft-table'><thead><tr>{ths}</tr></thead><tbody>{''.join(trs)}</tbody></table></div>"


def fmt_inr_short(value: float) -> str:
    """Format a rupee tick label in lakh (L) or crore (Cr), never k or M."""
    sign = "-" if value < 0 else ""
    av = abs(float(value))
    if av == 0:
        return "₹0"
    if av >= 1e7:
        v = av / 1e7
        return f"{sign}₹{v:.0f} Cr" if abs(v - round(v)) < 1e-6 else f"{sign}₹{v:.1f} Cr"
    if av >= 1e5:
        v = av / 1e5
        return f"{sign}₹{v:.0f} L" if abs(v - round(v)) < 1e-6 else f"{sign}₹{v:.1f} L"
    return f"{sign}₹{fmt_indian_num(round(av))}"


def apply_indian_rupee_ticks(fig: go.Figure, axis: str, vmin: float, vmax: float, n_steps: int = 5) -> None:
    """Set explicit Indian lakh/crore tick labels on a Plotly rupee axis (never k or M)."""
    lo = min(0.0, float(vmin))
    hi = max(0.0, float(vmax))
    span = max(hi - lo, 1.0)
    raw_step = span / max(n_steps, 1)
    # Pick a clean step in rupees (multiples of 0.5L, 1L, 2L, 2.5L, 5L, 10L, 25L, 50L, 1Cr)
    candidates = [10_000, 25_000, 50_000, 1_00_000, 2_00_000, 2_50_000, 5_00_000, 10_00_000, 25_00_000, 50_00_000, 1_00_00_000]
    step = next((c for c in candidates if c >= raw_step), candidates[-1])
    start = math.floor(lo / step) * step
    end = math.ceil(hi / step) * step
    vals = []
    cur = start
    while cur <= end + 1e-6:
        vals.append(cur)
        cur += step
    tick_cfg = dict(tickmode="array", tickvals=vals, ticktext=[fmt_inr_short(v) for v in vals])
    if axis == "x":
        fig.update_layout(xaxis=tick_cfg)
    else:
        fig.update_layout(yaxis=tick_cfg)


def clean_html_table(headers: list[str], rows: list[list[str]], right_align_cols: set[int] | None = None) -> str:
    """Return a clean, wrapped HTML table with subtle borders and Indian alignment."""
    right_align_cols = right_align_cols or set()
    ths = "".join(
        f"<th class='{'num' if i in right_align_cols else ''}'>{h}</th>" for i, h in enumerate(headers)
    )
    trs = []
    for row in rows:
        tds = []
        for i, cell in enumerate(row):
            cls = "num" if i in right_align_cols else ""
            if isinstance(cell, tuple):
                txt, extra_cls = cell
                tds.append(f"<td class='{cls} {extra_cls}'>{txt}</td>")
            else:
                tds.append(f"<td class='{cls}'>{cell}</td>")
        trs.append("<tr>" + "".join(tds) + "</tr>")
    return f"<table class='clean-table'><thead><tr>{ths}</tr></thead><tbody>{''.join(trs)}</tbody></table>"
