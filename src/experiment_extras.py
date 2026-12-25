"""Phase 4 enhancements: guardrails, MDE, exploratory city RCT effects, and DiD event study.

Additive isolated module — does not overwrite any existing phase4_*.csv outputs.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats
import statsmodels.formula.api as smf

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"
SEED = 42


def compute_mde(sd: float, n_ctrl: int, n_trt: int, alpha: float = 0.05, power: float = 0.80) -> float:
    """Two-sided normal-approx Minimum Detectable Effect (80% power, 5% alpha by default)."""
    z_a = float(stats.norm.ppf(1.0 - alpha / 2.0))
    z_b = float(stats.norm.ppf(power))
    return float((z_a + z_b) * sd * math.sqrt(1.0 / n_ctrl + 1.0 / n_trt))


def run_experiment_extras() -> dict:
    PROC.mkdir(parents=True, exist_ok=True)
    orders = pd.read_parquet(PROC / "orders_with_economics.parquet")
    cust = pd.read_parquet(PROC / "customer_experiment_panel.parquet")
    stores = pd.read_parquet(PROC / "stores_clean.parquet")

    # 1. Operational guardrails on post-launch orders (placed-order cancel %, delivered refund % count & GMV, on-time %)
    post = orders[orders["is_post_launch"]].copy()
    guard_rows = []
    for seg_lbl, seg_mask in [
        ("Night (00-04)", post["is_night"]),
        ("Day (06-00)", ~post["is_night"]),
        ("Overall (Post)", pd.Series(True, index=post.index)),
    ]:
        sub = post[seg_mask]
        c_sub = sub[sub["experiment_group"] == "control"]
        t_sub = sub[sub["experiment_group"] == "free_delivery"]

        for metric_lbl, fn_kind in [
            ("Cancel rate (% placed)", "cancel"),
            ("Refund rate (% delivered count)", "refund_cnt"),
            ("Refund rate (% gross GMV)", "refund_gmv"),
            ("On-time % (delivered)", "ontime"),
        ]:
            def _calc(df_g: pd.DataFrame) -> tuple[float, int, float]:
                if fn_kind == "cancel":
                    n = len(df_g)
                    p = float(df_g["is_cancelled"].mean()) if n else np.nan
                    se = math.sqrt(p * (1 - p) / n) if n else np.nan
                    return p * 100.0, n, se * 100.0
                d = df_g[df_g["is_delivered"]]
                n = len(d)
                if fn_kind == "refund_cnt":
                    p = float(d["has_refund"].mean()) if n else np.nan
                    se = math.sqrt(p * (1 - p) / n) if n else np.nan
                    return p * 100.0, n, se * 100.0
                if fn_kind == "ontime":
                    p = float(d["is_on_time"].mean()) if n else np.nan
                    se = math.sqrt(p * (1 - p) / n) if n else np.nan
                    return p * 100.0, n, se * 100.0
                # refund_gmv ratio (customer-level or order-level approx via ratio SE)
                gsum = float(d["gmv"].sum())
                rsum = float(d["refund_gmv"].abs().sum())
                ratio = rsum / gsum if gsum > 0 else np.nan
                if n > 1 and gsum > 0:
                    y = d["refund_gmv"].abs().to_numpy()
                    x = d["gmv"].to_numpy()
                    resid = y - ratio * x
                    se = math.sqrt(float((resid ** 2).sum())) / gsum
                else:
                    se = np.nan
                return ratio * 100.0, n, se * 100.0

            cv, cn, cse = _calc(c_sub)
            tv, tn, tse = _calc(t_sub)
            diff = tv - cv
            se_diff = math.sqrt(cse ** 2 + tse ** 2)
            z = diff / se_diff if se_diff > 0 else 0.0
            pval = float(2.0 * (1.0 - stats.norm.cdf(abs(z))))
            guard_rows.append({
                "segment": seg_lbl,
                "metric": metric_lbl,
                "control_val": round(cv, 3),
                "treatment_val": round(tv, 3),
                "diff_pp": round(diff, 3),
                "ci_low": round(diff - 1.96 * se_diff, 3),
                "ci_high": round(diff + 1.96 * se_diff, 3),
                "p_value": pval,
                "n_control": cn,
                "n_treatment": tn,
            })
    guard_df = pd.DataFrame(guard_rows)
    guard_df.to_csv(PROC / "phase4_guardrails.csv", index=False)

    # 2. Exploratory city-level treatment effects (customer-level Welch t-tests, NOT separate city RCTs!)
    city_rows = []
    for city in sorted(cust["city"].unique()):
        cg = cust[cust["city"] == city]
        ctrl = cg[cg["experiment_group"] == "control"]
        trt = cg[cg["experiment_group"] == "free_delivery"]
        for metric_col, metric_lbl in [
            ("post_night_cm_pre", "Night CM pre fixed (₹/cust)"),
            ("post_night_deliv_orders", "Night deliv orders / cust"),
            ("post_night_conv_deliv", "Night conversion"),
            ("post_day_cm_pre", "Day CM (₹/cust)"),
            ("post_all_cm_pre", "All-hours CM pre fixed (₹/cust)"),
        ]:
            x0 = ctrl[metric_col].to_numpy(dtype=float)
            x1 = trt[metric_col].to_numpy(dtype=float)
            m0, m1 = float(x0.mean()), float(x1.mean())
            diff = m1 - m0
            se = math.sqrt(float(x0.var(ddof=1)) / len(x0) + float(x1.var(ddof=1)) / len(x1))
            t_stat = diff / se if se > 0 else 0.0
            df_w = (
                (x0.var(ddof=1) / len(x0) + x1.var(ddof=1) / len(x1)) ** 2
                / ((x0.var(ddof=1) / len(x0)) ** 2 / (len(x0) - 1) + (x1.var(ddof=1) / len(x1)) ** 2 / (len(x1) - 1))
            )
            pval = float(2.0 * (1.0 - stats.t.cdf(abs(t_stat), df_w)))
            city_rows.append({
                "city": city,
                "metric": metric_lbl,
                "n_control": len(ctrl),
                "n_treatment": len(trt),
                "control_mean": round(m0, 4),
                "treatment_mean": round(m1, 4),
                "diff": round(diff, 4),
                "ci_low": round(diff - 1.96 * se, 4),
                "ci_high": round(diff + 1.96 * se, 4),
                "p_value": pval,
                "exploratory_note": "Exploratory subgroup (unadjusted for city multiplicity)",
            })
    city_eff_df = pd.DataFrame(city_rows)
    city_eff_df.to_csv(PROC / "phase4_exploratory_city_effects.csv", index=False)

    # 3. Minimum Detectable Effect (MDE) under explicit assumptions (alpha=0.05 two-sided, power=0.80)
    ctrl_all = cust[cust["experiment_group"] == "control"]
    trt_all = cust[cust["experiment_group"] == "free_delivery"]
    n0, n1 = len(ctrl_all), len(trt_all)
    mde_rows = []
    for col, lbl in [
        ("post_night_cm_pre", "Night CM pre fixed (₹/cust)"),
        ("post_night_deliv_orders", "Night deliv orders / cust"),
        ("post_night_conv_deliv", "Night conversion (prob)"),
        ("post_day_cm_pre", "Day CM (₹/cust)"),
        ("post_day_deliv_orders", "Day deliv orders / cust"),
        ("post_all_cm_pre", "All-hours CM pre fixed (₹/cust)"),
        ("post_all_deliv_orders", "All-hours deliv orders / cust"),
        ("post_all_conv_deliv", "Overall conversion (prob)"),
    ]:
        sd_ctrl = float(ctrl_all[col].std(ddof=1))
        mean_ctrl = float(ctrl_all[col].mean())
        mde_abs = compute_mde(sd_ctrl, n0, n1, alpha=0.05, power=0.80)
        mde_rows.append({
            "metric": lbl,
            "n_control": n0,
            "n_treatment": n1,
            "control_mean": round(mean_ctrl, 4),
            "control_sd": round(sd_ctrl, 4),
            "alpha": 0.05,
            "power": 0.80,
            "mde_abs": round(mde_abs, 4),
            "mde_rel_pct": round(mde_abs / mean_ctrl * 100.0, 2) if abs(mean_ctrl) > 1e-9 else None,
        })
    mde_df = pd.DataFrame(mde_rows)
    mde_df.to_csv(PROC / "phase4_mde.csv", index=False)

    # 4. Store-level DiD Event Study (W1..W16 relative to W8 reference week, store-clustered SEs)
    all_dates = sorted(orders["order_date_ist"].unique())
    store_ids = sorted(stores["store_id"].unique())
    grid = pd.MultiIndex.from_product([store_ids, all_dates], names=["store_id", "order_date_ist"]).to_frame(index=False)
    grid = grid.merge(stores[["store_id", "night_enabled"]], on="store_id", how="left")
    grid["week_num"] = ((pd.to_datetime(grid["order_date_ist"]) - pd.Timestamp("2026-08-03")).dt.days // 7) + 1
    daily = (
        orders.groupby(["store_id", "order_date_ist"], observed=True)
        .agg(
            all_deliv=("is_delivered", "sum"),
            all_cm_pre=("cm_pre_night_cost", "sum"),
            all_cm_post=("cm_post_night_cost", "sum"),
            day_deliv=("is_delivered", lambda s: s[~orders.loc[s.index, "is_night"]].sum()),
        )
        .reset_index()
    )
    panel = grid.merge(daily, on=["store_id", "order_date_ist"], how="left").fillna(0.0)
    panel["treat"] = panel["night_enabled"].astype(int)

    event_rows = []
    # Explicit treat x week indicators excluding reference week 8 (avoids Patsy rank-deficiency / naming quirk)
    wk_cols = []
    for wk in range(1, 17):
        if wk == 8:
            continue
        col_name = f"tw_{wk}"
        panel[col_name] = ((panel["treat"] == 1) & (panel["week_num"] == wk)).astype(float)
        wk_cols.append((wk, col_name))
    rhs = "C(store_id) + C(week_num) + " + " + ".join(c for _, c in wk_cols)
    for outcome_col, outcome_lbl in [
        ("all_deliv", "All-hours delivered orders / store-day"),
        ("all_cm_pre", "All-hours CM pre fixed / store-day (₹)"),
        ("all_cm_post", "All-hours CM post fixed / store-day (₹)"),
        ("day_deliv", "Day-only delivered orders / store-day"),
    ]:
        mod = smf.ols(f"{outcome_col} ~ {rhs}", data=panel).fit(cov_type="cluster", cov_kwds={"groups": panel["store_id"]})
        for wk in range(1, 17):
            rel_wk = wk - 8
            if wk == 8:
                est, se, pval = 0.0, 0.0, 1.0
            else:
                term = f"tw_{wk}"
                est = float(mod.params[term])
                se = float(mod.bse[term])
                pval = float(mod.pvalues[term])
            event_rows.append({
                "outcome": outcome_lbl,
                "week_num": wk,
                "rel_week": rel_wk,
                "period": "Pre-launch" if wk <= 8 else "Post-launch",
                "estimate": round(est, 3),
                "se_cluster": round(se, 3),
                "ci_low": round(est - 1.96 * se, 3),
                "ci_high": round(est + 1.96 * se, 3),
                "p_value": pval,
                "is_reference": wk == 8,
            })
    event_df = pd.DataFrame(event_rows)
    event_df.to_csv(PROC / "phase4_did_event_study.csv", index=False)

    # 5. Summary JSON of extras
    extras_summary = {
        "guardrails_count": len(guard_df),
        "exploratory_city_rows": len(city_eff_df),
        "mde_assumptions": "Two-sided alpha=0.05, power=0.80, normal approximation using control-group SD (unadjusted).",
        "event_study_reference_week": 8,
        "event_study_clusters": int(panel["store_id"].nunique()),
    }
    (PROC / "phase4_extras_summary.json").write_text(json.dumps(extras_summary, indent=2), encoding="utf-8")

    print("=== Guardrails (Night) ===")
    print(guard_df[guard_df["segment"] == "Night (00-04)"][["metric", "control_val", "treatment_val", "diff_pp", "ci_low", "ci_high", "p_value"]].to_string(index=False))
    print("\n=== MDE (80% power, alpha=0.05) ===")
    print(mde_df[["metric", "control_mean", "mde_abs", "mde_rel_pct"]].to_string(index=False))
    print(f"\nSaved event study ({len(event_df)} rows) & exploratory city effects ({len(city_eff_df)} rows).")
    return extras_summary


if __name__ == "__main__":
    run_experiment_extras()
