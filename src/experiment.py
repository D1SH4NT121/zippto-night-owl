"""Phase 4: Experiment readout (fee waiver) & night launch DiD analysis.

Separates two distinct business questions:
  1. Fee waiver experiment (RANDOMISED at customer level, N=42,000, incl. zero-order customers):
     control (Rs 25 night fee) vs free_delivery (Rs 0 night fee).
     Main metric: Contribution margin per assigned customer (night, day, overall),
     shown BOTH without and with night store fixed cost.
  2. Night delivery launch (NOT randomised at store level, 16 night-enabled vs 12 day-only stores):
     Difference-in-Differences (DiD) comparing pre-launch (W1-W8) vs post-launch (W9-W16),
     plus pre-launch parallel-trends check.

Outputs written to data/processed/ and report/phase4_experiment.md.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any
import numpy as np
import pandas as pd
from scipy import stats
import statsmodels.api as sm
import statsmodels.formula.api as smf
from statsmodels.stats.multitest import multipletests

SEED = 42
np.random.seed(SEED)
RNG = np.random.default_rng(SEED)

ROOT = Path(__file__).resolve().parents[1]
PROC_DIR = ROOT / "data" / "processed"
REPORT_DIR = ROOT / "report"

LAUNCH_DATE = pd.Timestamp("2026-09-28")
N_BOOT = 2000


# ---------------------------------------------------------------------------
# Statistical helpers
# ---------------------------------------------------------------------------

def welch_diff(x_t: np.ndarray, x_c: np.ndarray) -> dict[str, float]:
    """Two-sample Welch t-test for difference in means (T - C)."""
    n_t, n_c = len(x_t), len(x_c)
    m_t, m_c = float(np.mean(x_t)), float(np.mean(x_c))
    v_t, v_c = float(np.var(x_t, ddof=1)), float(np.var(x_c, ddof=1))
    diff = m_t - m_c
    se = float(np.sqrt(v_t / n_t + v_c / n_c))
    if se == 0.0:
        return {"mean_t": m_t, "mean_c": m_c, "diff": diff, "se": 0.0, "ci_low": diff, "ci_high": diff, "p_value": 1.0, "rel_pct": 0.0}
    # Welch-Satterthwaite degrees of freedom
    df_num = (v_t / n_t + v_c / n_c) ** 2
    df_den = ((v_t / n_t) ** 2) / (n_t - 1) + ((v_c / n_c) ** 2) / (n_c - 1)
    dof = df_num / df_den
    t_stat = diff / se
    p_val = float(2.0 * stats.t.sf(abs(t_stat), df=dof))
    t_crit = float(stats.t.ppf(0.975, df=dof))
    rel = (diff / abs(m_c) * 100.0) if m_c != 0 else np.nan
    return {
        "mean_t": m_t,
        "mean_c": m_c,
        "diff": diff,
        "se": se,
        "ci_low": diff - t_crit * se,
        "ci_high": diff + t_crit * se,
        "p_value": p_val,
        "rel_pct": float(rel),
    }


def delta_ratio_se(num: np.ndarray, den: np.ndarray) -> tuple[float, float]:
    """Ratio mean sum(num)/sum(den) and its delta-method SE across randomised units (customers)."""
    n = len(num)
    mu_n = float(np.mean(num))
    mu_d = float(np.mean(den))
    if mu_d == 0:
        return np.nan, np.nan
    r = mu_n / mu_d
    # Linearized influence function per customer
    z = (num - r * den) / mu_d
    var_r = float(np.var(z, ddof=1)) / n
    return r, float(np.sqrt(max(var_r, 0.0)))


def ratio_diff_delta_and_boot(
    num_t: np.ndarray, den_t: np.ndarray,
    num_c: np.ndarray, den_c: np.ndarray,
    n_boot: int = N_BOOT,
) -> dict[str, float]:
    """Compare ratio metrics (sum(num)/sum(den)) between T and C via delta method + bootstrap check."""
    r_t, se_t = delta_ratio_se(num_t, den_t)
    r_c, se_c = delta_ratio_se(num_c, den_c)
    diff = r_t - r_c
    se = float(np.sqrt(se_t ** 2 + se_c ** 2))
    z_stat = diff / se if se > 0 else 0.0
    p_val = float(2.0 * stats.norm.sf(abs(z_stat)))
    ci_low, ci_high = diff - 1.959964 * se, diff + 1.959964 * se

    # Cluster bootstrap at customer level (fixed RNG) as cross-check
    nt, nc = len(num_t), len(num_c)
    boot_diffs = np.empty(n_boot, dtype=float)
    for b in range(n_boot):
        it = RNG.integers(0, nt, size=nt)
        ic = RNG.integers(0, nc, size=nc)
        bt = num_t[it].sum() / den_t[it].sum()
        bc = num_c[ic].sum() / den_c[ic].sum()
        boot_diffs[b] = bt - bc
    b_low, b_high = float(np.percentile(boot_diffs, 2.5)), float(np.percentile(boot_diffs, 97.5))
    rel = (diff / abs(r_c) * 100.0) if r_c != 0 else np.nan
    return {
        "mean_t": float(r_t),
        "mean_c": float(r_c),
        "diff": float(diff),
        "se": float(se),
        "ci_low": float(ci_low),
        "ci_high": float(ci_high),
        "boot_ci_low": b_low,
        "boot_ci_high": b_high,
        "p_value": p_val,
        "rel_pct": float(rel),
    }


def cuped_adjust(y: np.ndarray, x: np.ndarray, is_t: np.ndarray) -> dict[str, float]:
    """CUPED variance-reduced difference in means using pre-period covariate x."""
    var_x = float(np.var(x, ddof=1))
    if var_x == 0:
        res = welch_diff(y[is_t], y[~is_t])
        res["theta"] = 0.0
        res["var_reduction_pct"] = 0.0
        return res
    # Pool covariance across both arms (standard Deng et al. 2013; unbiased under randomisation)
    cov_xy = float(np.cov(y, x, ddof=1)[0, 1])
    theta = cov_xy / var_x
    x_bar = float(np.mean(x))
    y_cuped = y - theta * (x - x_bar)
    res = welch_diff(y_cuped[is_t], y_cuped[~is_t])
    var_orig = float(np.var(y, ddof=1))
    var_adj = float(np.var(y_cuped, ddof=1))
    res["theta"] = theta
    res["var_reduction_pct"] = (1.0 - var_adj / var_orig) * 100.0 if var_orig > 0 else 0.0
    return res


def smd(x_t: np.ndarray, x_c: np.ndarray) -> float:
    """Standardized mean difference (balance diagnostic; |SMD| < 0.10 = well balanced)."""
    v_pool = 0.5 * (float(np.var(x_t, ddof=1)) + float(np.var(x_c, ddof=1)))
    if v_pool == 0:
        return 0.0
    return (float(np.mean(x_t)) - float(np.mean(x_c))) / float(np.sqrt(v_pool))


# ---------------------------------------------------------------------------
# Main analysis
# ---------------------------------------------------------------------------

def build_customer_panel(orders: pd.DataFrame, customers: pd.DataFrame, exp: pd.DataFrame) -> pd.DataFrame:
    """Build exact 42,000-row customer-level panel including zero-order assigned customers."""
    base = exp.merge(customers, on="customer_id", how="left", validate="one_to_one")
    assert len(base) == 42_000, f"Expected 42,000 assigned customers, got {len(base)}"
    base["tenure_days"] = (LAUNCH_DATE - pd.to_datetime(base["signup_date"])).dt.days.astype(float)

    def agg_slice(mask: pd.Series, prefix: str) -> pd.DataFrame:
        sub = orders.loc[mask]
        g = (
            sub.groupby("customer_id")
            .agg(
                placed_orders=("order_id", "count"),
                deliv_orders=("is_delivered", "sum"),
                gross_gmv=("gross_gmv_canon", "sum"),
                net_gmv=("net_gmv_canon", "sum"),
                net_rev=("net_revenue", "sum"),
                cm_pre=("cm_pre_night_cost", "sum"),
                night_cost_ord_alloc=("night_store_cost_applied", "sum"),
                cm_post_ord_alloc=("cm_post_night_cost", "sum"),
                fee_rev=("delivery_fee_rev", "sum"),
                discount_deliv=("discount", lambda s: s[sub.loc[s.index, "is_delivered"]].sum()),
                refunds_n=("has_refund", "sum"),
            )
            .reset_index()
        )
        rename = {c: f"{prefix}_{c}" for c in g.columns if c != "customer_id"}
        return g.rename(columns=rename)

    slices = [
        (orders["period"] == "pre_launch", "pre"),
        (orders["period"] == "post_launch", "post_all"),
        ((orders["period"] == "post_launch") & (~orders["is_night"]), "post_day"),
        ((orders["period"] == "post_launch") & (orders["is_night"]), "post_night"),
    ]
    cust = base
    for m, pfx in slices:
        cust = cust.merge(agg_slice(m, pfx), on="customer_id", how="left")

    num_cols = [c for c in cust.columns if c.startswith(("pre_", "post_"))]
    cust[num_cols] = cust[num_cols].fillna(0.0)

    # Assigned-share fixed night store cost (Rs 2,060,800 / 42,000 = Rs 49.0667 per assigned customer)
    total_fixed_night = float(orders["night_store_cost_applied"].sum())
    cust["night_fixed_assigned_share"] = total_fixed_night / len(cust)
    cust["post_night_cm_post_assigned"] = cust["post_night_cm_pre"] - cust["night_fixed_assigned_share"]
    cust["post_all_cm_post_assigned"] = cust["post_all_cm_pre"] - cust["night_fixed_assigned_share"]

    # Conversion flags (explicitly defined on DELIVERED orders; no session data exists)
    for pfx in ["pre", "post_all", "post_day", "post_night"]:
        cust[f"{pfx}_conv_deliv"] = (cust[f"{pfx}_deliv_orders"] >= 1).astype(float)
        cust[f"{pfx}_conv_placed"] = (cust[f"{pfx}_placed_orders"] >= 1).astype(float)

    return cust


def run_randomisation_checks(cust: pd.DataFrame) -> dict[str, Any]:
    counts = cust["experiment_group"].value_counts().to_dict()
    n_t = int(counts["free_delivery"])
    n_c = int(counts["control"])
    n_tot = n_t + n_c
    # SRM chi-square goodness of fit vs 50/50
    chi2_srm, p_srm = stats.chisquare([n_t, n_c], f_exp=[n_tot / 2, n_tot / 2])

    # City balance chi-square
    ct_city = pd.crosstab(cust["city"], cust["experiment_group"])
    chi2_city, p_city, dof_city, _ = stats.chi2_contingency(ct_city)

    # Pre-period & tenure numeric balance
    is_t = cust["experiment_group"].eq("free_delivery").to_numpy()
    bal_rows = []
    # Continuous/count metrics per assigned customer
    for col, label in [
        ("tenure_days", "Customer tenure (days at launch)"),
        ("pre_conv_deliv", "Pre-period conversion (>=1 deliv)"),
        ("pre_deliv_orders", "Pre-period delivered orders/customer"),
        ("pre_gross_gmv", "Pre-period gross GMV/customer (Rs)"),
        ("pre_cm_pre", "Pre-period contribution margin/customer (Rs)"),
    ]:
        yt, yc = cust.loc[is_t, col].to_numpy(), cust.loc[~is_t, col].to_numpy()
        w = welch_diff(yt, yc)
        bal_rows.append(
            {
                "variable": label,
                "control_mean": round(w["mean_c"], 4),
                "treatment_mean": round(w["mean_t"], 4),
                "diff_t_minus_c": round(w["diff"], 4),
                "smd": round(smd(yt, yc), 4),
                "p_value": float(w["p_value"]),
            }
        )
    # Ratio metrics for pre-period balance: AOV and margin per delivered order
    for num_c, den_c, label in [
        ("pre_gross_gmv", "pre_deliv_orders", "Pre-period AOV (Rs/deliv order)"),
        ("pre_cm_pre", "pre_deliv_orders", "Pre-period CM (Rs/deliv order)"),
    ]:
        rr = ratio_diff_delta_and_boot(
            cust.loc[is_t, num_c].to_numpy(), cust.loc[is_t, den_c].to_numpy(),
            cust.loc[~is_t, num_c].to_numpy(), cust.loc[~is_t, den_c].to_numpy(),
            n_boot=500,
        )
        bal_rows.append(
            {
                "variable": label,
                "control_mean": round(rr["mean_c"], 4),
                "treatment_mean": round(rr["mean_t"], 4),
                "diff_t_minus_c": round(rr["diff"], 4),
                "smd": np.nan,
                "p_value": round(rr["p_value"], 4),
            }
        )

    bal_df = pd.DataFrame(bal_rows)
    city_share = (ct_city.div(ct_city.sum(axis=0), axis=1) * 100).round(2)
    return {
        "srm": {
            "n_control": n_c,
            "n_free_delivery": n_t,
            "share_free_delivery_pct": round(n_t / n_tot * 100, 3),
            "chi2": round(float(chi2_srm), 4),
            "p_value": round(float(p_srm), 4),
            "pass_alpha_0_01": bool(p_srm >= 0.01),
        },
        "city_balance": {
            "chi2": round(float(chi2_city), 4),
            "dof": int(dof_city),
            "p_value": round(float(p_city), 4),
            "pass_alpha_0_05": bool(p_city >= 0.05),
            "city_counts": ct_city.to_dict(),
            "city_shares_pct": city_share.to_dict(),
        },
        "balance_table": bal_df,
    }


def run_experiment_metrics(cust: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Compute unadjusted, CUPED, delta/bootstrap ratio metrics, and multiple-test corrections."""
    is_t = cust["experiment_group"].eq("free_delivery").to_numpy()
    rows: list[dict[str, Any]] = []

    def add_mean_metric(segment: str, metric: str, col: str, cuped_col: str | None, is_primary: bool = False) -> None:
        y = cust[col].to_numpy()
        w = welch_diff(y[is_t], y[~is_t])
        row: dict[str, Any] = {
            "segment": segment,
            "metric": metric,
            "method": "Welch t-test (unadj)",
            "is_primary": is_primary,
            "control": w["mean_c"],
            "treatment": w["mean_t"],
            "diff": w["diff"],
            "rel_pct": w["rel_pct"],
            "ci_low": w["ci_low"],
            "ci_high": w["ci_high"],
            "p_raw": w["p_value"],
            "boot_ci_low": np.nan,
            "boot_ci_high": np.nan,
            "var_red_pct": 0.0,
        }
        rows.append(row)
        if cuped_col is not None:
            c = cuped_adjust(y, cust[cuped_col].to_numpy(), is_t)
            rows.append(
                {
                    "segment": segment,
                    "metric": metric,
                    "method": f"CUPED (cov={cuped_col})",
                    "is_primary": is_primary,
                    "control": c["mean_c"],
                    "treatment": c["mean_t"],
                    "diff": c["diff"],
                    "rel_pct": c["rel_pct"],
                    "ci_low": c["ci_low"],
                    "ci_high": c["ci_high"],
                    "p_raw": c["p_value"],
                    "boot_ci_low": np.nan,
                    "boot_ci_high": np.nan,
                    "var_red_pct": c["var_reduction_pct"],
                }
            )

    def add_ratio_metric(segment: str, metric: str, num_col: str, den_col: str) -> None:
        r = ratio_diff_delta_and_boot(
            cust.loc[is_t, num_col].to_numpy(), cust.loc[is_t, den_col].to_numpy(),
            cust.loc[~is_t, num_col].to_numpy(), cust.loc[~is_t, den_col].to_numpy(),
            n_boot=N_BOOT,
        )
        rows.append(
            {
                "segment": segment,
                "metric": metric,
                "method": "Delta method (+2000 boot)",
                "is_primary": False,
                "control": r["mean_c"],
                "treatment": r["mean_t"],
                "diff": r["diff"],
                "rel_pct": r["rel_pct"],
                "ci_low": r["ci_low"],
                "ci_high": r["ci_high"],
                "p_raw": r["p_value"],
                "boot_ci_low": r["boot_ci_low"],
                "boot_ci_high": r["boot_ci_high"],
                "var_red_pct": np.nan,
            }
        )

    # NIGHT (00-04 IST)
    add_mean_metric("Night (00-04)", "CM pre fixed / assigned cust (Rs)", "post_night_cm_pre", "pre_cm_pre", is_primary=True)
    add_mean_metric("Night (00-04)", "CM post fixed [assigned share] / cust (Rs)", "post_night_cm_post_assigned", "pre_cm_pre", is_primary=True)
    add_mean_metric("Night (00-04)", "CM post fixed [order alloc] / cust (Rs)", "post_night_cm_post_ord_alloc", "pre_cm_pre", is_primary=False)
    add_mean_metric("Night (00-04)", "Conversion (>=1 deliv order)", "post_night_conv_deliv", "pre_conv_deliv")
    add_mean_metric("Night (00-04)", "Delivered orders / assigned cust", "post_night_deliv_orders", "pre_deliv_orders")
    add_ratio_metric("Night (00-04)", "AOV gross (Rs / deliv order)", "post_night_gross_gmv", "post_night_deliv_orders")
    add_ratio_metric("Night (00-04)", "CM pre fixed (Rs / deliv order)", "post_night_cm_pre", "post_night_deliv_orders")

    # DAY (06-00 IST) — cannibalisation check!
    add_mean_metric("Day (06-00)", "CM / assigned cust (Rs)", "post_day_cm_pre", "pre_cm_pre", is_primary=True)
    add_mean_metric("Day (06-00)", "Conversion (>=1 deliv order)", "post_day_conv_deliv", "pre_conv_deliv")
    add_mean_metric("Day (06-00)", "Delivered orders / assigned cust", "post_day_deliv_orders", "pre_deliv_orders")
    add_ratio_metric("Day (06-00)", "AOV gross (Rs / deliv order)", "post_day_gross_gmv", "post_day_deliv_orders")
    add_ratio_metric("Day (06-00)", "CM (Rs / deliv order)", "post_day_cm_pre", "post_day_deliv_orders")

    # OVERALL (ALL HOURS)
    add_mean_metric("Overall", "CM pre fixed / assigned cust (Rs)", "post_all_cm_pre", "pre_cm_pre", is_primary=True)
    add_mean_metric("Overall", "CM post fixed [assigned share] / cust (Rs)", "post_all_cm_post_assigned", "pre_cm_pre", is_primary=True)
    add_mean_metric("Overall", "CM post fixed [order alloc] / cust (Rs)", "post_all_cm_post_ord_alloc", "pre_cm_pre", is_primary=False)
    add_mean_metric("Overall", "Conversion (>=1 deliv order)", "post_all_conv_deliv", "pre_conv_deliv")
    add_mean_metric("Overall", "Delivered orders / assigned cust", "post_all_deliv_orders", "pre_deliv_orders")
    add_ratio_metric("Overall", "AOV gross (Rs / deliv order)", "post_all_gross_gmv", "post_all_deliv_orders")
    add_ratio_metric("Overall", "CM pre fixed (Rs / deliv order)", "post_all_cm_pre", "post_all_deliv_orders")

    res_df = pd.DataFrame(rows)

    # Apply multiple-testing correction (BH-FDR & Bonferroni) to the primary inference family:
    # one row per (segment, metric) preferring CUPED where available, else Delta method
    family_mask = res_df["method"].str.startswith("CUPED") | res_df["method"].str.startswith("Delta")
    # Exclude the alternative 'order alloc' fixed-cost row from the primary family? Keep clearly tagged!
    fam = res_df.loc[family_mask & ~res_df["metric"].str.contains("order alloc") & ~res_df["metric"].str.contains("assigned share")].copy()
    _, q_bh, _, _ = multipletests(fam["p_raw"].to_numpy(), alpha=0.05, method="fdr_bh")
    _, p_bonf, _, _ = multipletests(fam["p_raw"].to_numpy(), alpha=0.05, method="bonferroni")
    fam["q_bh_fdr"] = q_bh
    fam["p_bonferroni"] = p_bonf
    fam["sig_bh_05"] = q_bh < 0.05
    fam["sig_bonf_05"] = p_bonf < 0.05

    # Merge adjusted p-values back into res_df (NaN for non-family duplicate rows)
    res_df = res_df.merge(
        fam[["segment", "metric", "method", "q_bh_fdr", "p_bonferroni", "sig_bh_05", "sig_bonf_05"]],
        on=["segment", "metric", "method"],
        how="left",
    )

    # Also compute city-level subgroup effects on Night CM pre fixed / customer & Overall CM pre fixed / customer
    sub_rows = []
    for city in sorted(cust["city"].unique()):
        cc = cust[cust["city"] == city]
        it = cc["experiment_group"].eq("free_delivery").to_numpy()
        for seg, col in [("Night (00-04)", "post_night_cm_pre"), ("Night (00-04) orders", "post_night_deliv_orders"), ("Day (06-00)", "post_day_cm_pre"), ("Overall", "post_all_cm_pre")]:
            w = welch_diff(cc.loc[it, col].to_numpy(), cc.loc[~it, col].to_numpy())
            sub_rows.append(
                {
                    "city": city,
                    "metric": seg,
                    "n_control": int((~it).sum()),
                    "n_treatment": int(it.sum()),
                    "control": round(w["mean_c"], 4),
                    "treatment": round(w["mean_t"], 4),
                    "diff": round(w["diff"], 4),
                    "ci_low": round(w["ci_low"], 4),
                    "ci_high": round(w["ci_high"], 4),
                    "p_value": float(w["p_value"]),
                }
            )
    city_sub_df = pd.DataFrame(sub_rows)
    return res_df, city_sub_df


def run_novelty_analysis(orders: pd.DataFrame, exp: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Weekly treatment effect (experiment weeks 1..8 = overall weeks 9..16) + linear trend test."""
    post = orders[orders["period"] == "post_launch"].copy()
    post["exp_week"] = post["week_num"] - 8  # 1..8
    n_t = int(exp["experiment_group"].eq("free_delivery").sum())
    n_c = int(exp["experiment_group"].eq("control").sum())

    # Aggregate customer x week for exact per-customer SEs
    all_weeks = list(range(1, 9))
    grid = exp[["customer_id", "experiment_group"]].merge(
        pd.DataFrame({"exp_week": all_weeks}), how="cross"
    )
    cw_night = (
        post[post["is_night"]]
        .groupby(["customer_id", "exp_week"])
        .agg(night_orders=("is_delivered", "sum"), night_cm=("cm_pre_night_cost", "sum"))
        .reset_index()
    )
    cw_day = (
        post[~post["is_night"]]
        .groupby(["customer_id", "exp_week"])
        .agg(day_orders=("is_delivered", "sum"), day_cm=("cm_pre_night_cost", "sum"))
        .reset_index()
    )
    panel = grid.merge(cw_night, on=["customer_id", "exp_week"], how="left").merge(cw_day, on=["customer_id", "exp_week"], how="left")
    panel[["night_orders", "night_cm", "day_orders", "day_cm"]] = panel[["night_orders", "night_cm", "day_orders", "day_cm"]].fillna(0.0)
    panel["all_cm"] = panel["night_cm"] + panel["day_cm"]

    wk_rows = []
    for wk in all_weeks:
        pw = panel[panel["exp_week"] == wk]
        it = pw["experiment_group"].eq("free_delivery").to_numpy()
        w_no = welch_diff(pw.loc[it, "night_orders"].to_numpy(), pw.loc[~it, "night_orders"].to_numpy())
        w_nc = welch_diff(pw.loc[it, "night_cm"].to_numpy(), pw.loc[~it, "night_cm"].to_numpy())
        w_do = welch_diff(pw.loc[it, "day_orders"].to_numpy(), pw.loc[~it, "day_orders"].to_numpy())
        w_ac = welch_diff(pw.loc[it, "all_cm"].to_numpy(), pw.loc[~it, "all_cm"].to_numpy())
        wk_start = str(post.loc[post["exp_week"] == wk, "week_start_ist"].min().date())
        wk_rows.append(
            {
                "exp_week": wk,
                "week_start": wk_start,
                "night_orders_c": w_no["mean_c"],
                "night_orders_t": w_no["mean_t"],
                "night_orders_diff": w_no["diff"],
                "night_orders_se": w_no["se"],
                "night_orders_rel_pct": w_no["rel_pct"],
                "night_cm_diff": w_nc["diff"],
                "night_cm_se": w_nc["se"],
                "day_orders_diff": w_do["diff"],
                "day_orders_se": w_do["se"],
                "all_cm_diff": w_ac["diff"],
                "all_cm_se": w_ac["se"],
            }
        )
    wk_df = pd.DataFrame(wk_rows)

    # Trend test via WLS (inverse-variance weighted linear regression of weekly effect on exp_week)
    # AND customer-week interaction OLS with customer-clustered SEs as robust check!
    trend_results: dict[str, Any] = {}
    for metric, diff_col, se_col, panel_col in [
        ("night_orders_per_cust", "night_orders_diff", "night_orders_se", "night_orders"),
        ("night_cm_per_cust", "night_cm_diff", "night_cm_se", "night_cm"),
        ("day_orders_per_cust", "day_orders_diff", "day_orders_se", "day_orders"),
        ("all_cm_per_cust", "all_cm_diff", "all_cm_se", "all_cm"),
    ]:
        # WLS on 8 weekly points
        x_w = sm.add_constant(wk_df["exp_week"].to_numpy(dtype=float))
        y_w = wk_df[diff_col].to_numpy(dtype=float)
        wts = 1.0 / (wk_df[se_col].to_numpy(dtype=float) ** 2)
        wls = sm.WLS(y_w, x_w, weights=wts).fit()
        # Customer-clustered interaction check: y ~ treat * exp_week (clustered on customer_id)
        panel["treat"] = panel["experiment_group"].eq("free_delivery").astype(float)
        panel["t_x_wk"] = panel["treat"] * panel["exp_week"]
        ols_cl = smf.ols(f"{panel_col} ~ treat + exp_week + t_x_wk", data=panel).fit(
            cov_type="cluster", cov_kwds={"groups": panel["customer_id"]}
        )
        trend_results[metric] = {
            "w1_2_avg_diff": round(float(wk_df.loc[wk_df["exp_week"].isin([1, 2]), diff_col].mean()), 5),
            "w7_8_avg_diff": round(float(wk_df.loc[wk_df["exp_week"].isin([7, 8]), diff_col].mean()), 5),
            "wls_slope_per_week": round(float(wls.params[1]), 5),
            "wls_se": round(float(wls.bse[1]), 5),
            "wls_p_value": round(float(wls.pvalues[1]), 4),
            "cluster_ols_slope_per_week": round(float(ols_cl.params["t_x_wk"]), 5),
            "cluster_ols_se": round(float(ols_cl.bse["t_x_wk"]), 5),
            "cluster_ols_p_value": float(ols_cl.pvalues["t_x_wk"]),
        }
    return wk_df, trend_results


def run_night_launch_did(orders: pd.DataFrame, stores: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    """Difference-in-Differences (non-randomised store rollout): 16 night-enabled vs 12 day-only stores."""
    dates = sorted(orders["order_date_ist"].unique())
    store_day_grid = stores[["store_id", "city", "night_enabled"]].merge(
        pd.DataFrame({"order_date_ist": dates}), how="cross"
    )
    store_day_grid["post"] = (store_day_grid["order_date_ist"] >= LAUNCH_DATE).astype(int)
    store_day_grid["treat"] = store_day_grid["night_enabled"].astype(int)
    store_day_grid["did"] = store_day_grid["post"] * store_day_grid["treat"]
    store_day_grid["week_start_ist"] = store_day_grid["order_date_ist"] - pd.to_timedelta(
        store_day_grid["order_date_ist"].dt.dayofweek, unit="D"
    )
    min_d = store_day_grid["order_date_ist"].min()
    store_day_grid["week_num"] = ((store_day_grid["week_start_ist"] - min_d).dt.days // 7 + 1).astype(int)

    # Aggregate ALL hours and DAY-only per store-day
    all_sd = (
        orders.groupby(["store_id", "order_date_ist"])
        .agg(
            all_deliv=("is_delivered", "sum"),
            all_gross_gmv=("gross_gmv_canon", "sum"),
            all_net_gmv=("net_gmv_canon", "sum"),
            all_cm_pre=("cm_pre_night_cost", "sum"),
            night_fixed=("night_store_cost_applied", "sum"),
            all_cm_post=("cm_post_night_cost", "sum"),
        )
        .reset_index()
    )
    day_sd = (
        orders[~orders["is_night"]]
        .groupby(["store_id", "order_date_ist"])
        .agg(
            day_deliv=("is_delivered", "sum"),
            day_gross_gmv=("gross_gmv_canon", "sum"),
            day_cm_pre=("cm_pre_night_cost", "sum"),
        )
        .reset_index()
    )
    sd = store_day_grid.merge(all_sd, on=["store_id", "order_date_ist"], how="left").merge(
        day_sd, on=["store_id", "order_date_ist"], how="left"
    )
    val_cols = ["all_deliv", "all_gross_gmv", "all_net_gmv", "all_cm_pre", "night_fixed", "all_cm_post", "day_deliv", "day_gross_gmv", "day_cm_pre"]
    sd[val_cols] = sd[val_cols].fillna(0.0)

    # Ensure fixed cost = 2300 for every treated store-day post launch (0 otherwise)
    assert np.allclose(sd["night_fixed"], sd["did"] * 2300.0)

    # Store-period means for transparent 2x2 table + DiD regression clustered by store_id
    did_rows = []
    outcomes = [
        ("all_deliv", "All-hours delivered orders / store-day"),
        ("all_gross_gmv", "All-hours gross GMV / store-day (Rs)"),
        ("all_net_gmv", "All-hours net GMV / store-day (Rs)"),
        ("all_cm_pre", "All-hours CM pre fixed / store-day (Rs)"),
        ("all_cm_post", "All-hours CM post fixed / store-day (Rs)"),
        ("day_deliv", "Day-only delivered orders / store-day"),
        ("day_gross_gmv", "Day-only gross GMV / store-day (Rs)"),
        ("day_cm_pre", "Day-only CM / store-day (Rs)"),
    ]
    for col, label in outcomes:
        m_pre_c = float(sd.loc[(sd["treat"] == 0) & (sd["post"] == 0), col].mean())
        m_post_c = float(sd.loc[(sd["treat"] == 0) & (sd["post"] == 1), col].mean())
        m_pre_t = float(sd.loc[(sd["treat"] == 1) & (sd["post"] == 0), col].mean())
        m_post_t = float(sd.loc[(sd["treat"] == 1) & (sd["post"] == 1), col].mean())
        did_est = (m_post_t - m_pre_t) - (m_post_c - m_pre_c)

        # OLS with store-clustered SEs
        mod = smf.ols(f"{col} ~ treat + post + did", data=sd).fit(
            cov_type="cluster", cov_kwds={"groups": sd["store_id"]}
        )
        # Also include store + date fixed effects (TWFE) check
        mod_fe = smf.ols(f"{col} ~ did + C(store_id) + C(order_date_ist)", data=sd).fit(
            cov_type="cluster", cov_kwds={"groups": sd["store_id"]}
        )
        assert abs(did_est - float(mod.params["did"])) < 1e-6
        assert abs(did_est - float(mod_fe.params["did"])) < 1e-6
        ci_lo, ci_hi = mod.conf_int().loc["did"].tolist()
        did_rows.append(
            {
                "outcome": label,
                "ctrl_pre": round(m_pre_c, 2),
                "ctrl_post": round(m_post_c, 2),
                "ctrl_delta": round(m_post_c - m_pre_c, 2),
                "treat_pre": round(m_pre_t, 2),
                "treat_post": round(m_post_t, 2),
                "treat_delta": round(m_post_t - m_pre_t, 2),
                "did_estimate": round(did_est, 2),
                "se_store_cluster": round(float(mod.bse["did"]), 2),
                "ci_low": round(float(ci_lo), 2),
                "ci_high": round(float(ci_hi), 2),
                "p_value": float(mod.pvalues["did"]),
                "fe_p_value": float(mod_fe.pvalues["did"]),
            }
        )
    did_df = pd.DataFrame(did_rows)

    # Pre-launch parallel-trends test (Weeks 1..8) on all_deliv, all_cm_pre, day_deliv
    pre_sd = sd[sd["post"] == 0].copy()
    pre_sd["t_x_wk"] = pre_sd["treat"] * pre_sd["week_num"]
    pt_results: dict[str, Any] = {}
    for col in ["all_deliv", "all_cm_pre", "day_deliv"]:
        pt_mod = smf.ols(f"{col} ~ treat + week_num + t_x_wk", data=pre_sd).fit(
            cov_type="cluster", cov_kwds={"groups": pre_sd["store_id"]}
        )
        pt_results[col] = {
            "pre_trend_diff_slope": round(float(pt_mod.params["t_x_wk"]), 4),
            "se": round(float(pt_mod.bse["t_x_wk"]), 4),
            "p_value": round(float(pt_mod.pvalues["t_x_wk"]), 4),
            "parallel_trends_ok_alpha_05": bool(pt_mod.pvalues["t_x_wk"] >= 0.05),
        }

    # Weekly event-study table (treat - ctrl relative to store-week mean)
    wk_did = (
        sd.groupby(["week_num", "treat"])
        .agg(
            all_deliv=("all_deliv", "mean"),
            all_cm_pre=("all_cm_pre", "mean"),
            all_cm_post=("all_cm_post", "mean"),
            day_deliv=("day_deliv", "mean"),
        )
        .unstack("treat")
    )
    es_rows = []
    for wk in sorted(sd["week_num"].unique()):
        es_rows.append(
            {
                "week_num": int(wk),
                "period": "pre" if wk <= 8 else "post",
                "all_deliv_diff": round(float(wk_did.loc[wk, ("all_deliv", 1)] - wk_did.loc[wk, ("all_deliv", 0)]), 2),
                "all_cm_pre_diff": round(float(wk_did.loc[wk, ("all_cm_pre", 1)] - wk_did.loc[wk, ("all_cm_pre", 0)]), 2),
                "all_cm_post_diff": round(float(wk_did.loc[wk, ("all_cm_post", 1)] - wk_did.loc[wk, ("all_cm_post", 0)]), 2),
                "day_deliv_diff": round(float(wk_did.loc[wk, ("day_deliv", 1)] - wk_did.loc[wk, ("day_deliv", 0)]), 2),
            }
        )
    es_df = pd.DataFrame(es_rows)
    return did_df, es_df, pt_results


def run_phase4() -> None:
    PROC_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    orders = pd.read_parquet(PROC_DIR / "orders_with_economics.parquet")
    customers = pd.read_parquet(PROC_DIR / "customers_clean.parquet")
    stores = pd.read_parquet(PROC_DIR / "stores_clean.parquet")
    exp = pd.read_parquet(PROC_DIR / "experiment_clean.parquet")

    # 1. Customer-level panel (all 42,000 assigned customers)
    cust = build_customer_panel(orders, customers, exp)
    cust.to_parquet(PROC_DIR / "customer_experiment_panel.parquet", index=False)

    # 2. Randomisation checks (SRM + balance)
    rand_checks = run_randomisation_checks(cust)
    rand_checks["balance_table"].to_csv(PROC_DIR / "phase4_balance.csv", index=False)

    # 3. Treatment effects (customer level, CUPED, delta/boot, BH-FDR & Bonferroni)
    effects_df, city_sub_df = run_experiment_metrics(cust)
    effects_df.to_csv(PROC_DIR / "phase4_experiment_effects.csv", index=False)
    city_sub_df.to_csv(PROC_DIR / "phase4_city_subgroups.csv", index=False)

    # 4. Novelty analysis (weekly effects + trend test)
    novelty_df, trend_res = run_novelty_analysis(orders, exp)
    novelty_df.to_csv(PROC_DIR / "phase4_novelty_weekly.csv", index=False)

    # 5. Night launch DiD (separate non-randomised question!)
    did_df, es_df, pt_res = run_night_launch_did(orders, stores)
    did_df.to_csv(PROC_DIR / "phase4_night_launch_did.csv", index=False)
    es_df.to_csv(PROC_DIR / "phase4_night_launch_weekly.csv", index=False)

    # 6. Check refund right-censoring / extra threats
    last_day = orders["order_date_ist"].max()
    max_ref_lag_h = 6.0  # verified in Phase 1
    zero_all = int((cust["post_all_deliv_orders"] == 0).sum())
    zero_night = int((cust["post_night_deliv_orders"] == 0).sum())
    zero_day = int((cust["post_day_deliv_orders"] == 0).sum())

    # Exact aggregate incremental Rs from fee waiver (treatment vs control scaled per 21,098 treated customers)
    n_t = rand_checks["srm"]["n_free_delivery"]
    n_c = rand_checks["srm"]["n_control"]
    night_cm_eff = float(
        effects_df.loc[
            (effects_df["segment"] == "Night (00-04)")
            & (effects_df["metric"] == "CM pre fixed / assigned cust (Rs)")
            & (effects_df["method"].str.startswith("CUPED")),
            "diff",
        ].iloc[0]
    )
    overall_cm_eff = float(
        effects_df.loc[
            (effects_df["segment"] == "Overall")
            & (effects_df["metric"] == "CM pre fixed / assigned cust (Rs)")
            & (effects_df["method"].str.startswith("CUPED")),
            "diff",
        ].iloc[0]
    )

    summary = {
        "seed": SEED,
        "n_boot": N_BOOT,
        "assigned_customers": int(len(cust)),
        "zero_deliv_customers_post": {
            "overall": zero_all,
            "day": zero_day,
            "night": zero_night,
        },
        "srm": rand_checks["srm"],
        "city_balance": {k: v for k, v in rand_checks["city_balance"].items() if k != "city_counts"},
        "headline_incremental_inr_for_treated_arm": {
            "night_cm_pre_per_cust_cuped": round(night_cm_eff, 4),
            "night_cm_pre_total_treated_arm_inr": round(night_cm_eff * n_t, 2),
            "overall_cm_pre_per_cust_cuped": round(overall_cm_eff, 4),
            "overall_cm_pre_total_treated_arm_inr": round(overall_cm_eff * n_t, 2),
        },
        "novelty_trends": trend_res,
        "did_parallel_trends": pt_res,
        "data_end_date": str(last_day.date()),
        "refund_lag_hours": max_ref_lag_h,
    }
    (PROC_DIR / "phase4_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    # Build clean Markdown report
    def df_to_md(d: pd.DataFrame, dec: int = 3) -> str:
        cols = list(d.columns)
        lines = ["| " + " | ".join(cols) + " |", "|" + "|".join(["---"] * len(cols)) + "|"]
        for _, r in d.iterrows():
            vals = []
            for c in cols:
                v = r[c]
                if isinstance(v, (bool, np.bool_)):
                    vals.append("Yes" if v else "No")
                elif isinstance(v, (float, np.floating)):
                    vals.append("—" if pd.isna(v) else f"{v:,.{dec}f}")
                elif isinstance(v, (int, np.integer)):
                    vals.append(f"{int(v):,}")
                else:
                    vals.append(str(v))
            lines.append("| " + " | ".join(vals) + "|")
        return "\n".join(lines)

    # Compact headline table (CUPED / Delta)
    try:
        from src.accounting import fmt_pvalue
    except ImportError:
        from accounting import fmt_pvalue
    fmt_eff = effects_df.copy()
    for c in ["control", "treatment", "diff", "ci_low", "ci_high", "boot_ci_low", "boot_ci_high"]:
        fmt_eff[c] = fmt_eff[c].round(3)
    fmt_eff["rel_pct"] = fmt_eff["rel_pct"].round(2)
    fmt_eff["var_red_pct"] = fmt_eff["var_red_pct"].round(2)
    for c in ["p_raw", "q_bh_fdr", "p_bonferroni"]:
        fmt_eff[c] = fmt_eff[c].map(fmt_pvalue)

    # Dynamic values for fixed-cost allocation explanation (never hardcoded!)
    fc_assigned_per_cust = float(cust["night_fixed_assigned_share"].iloc[0])
    fc_ord_t = float(cust.loc[cust["experiment_group"] == "free_delivery", "post_night_night_cost_ord_alloc"].mean())
    fc_ord_c = float(cust.loc[cust["experiment_group"] == "control", "post_night_night_cost_ord_alloc"].mean())

    md = [
        "# Phase 4: Experiment Readout & Night Launch DiD",
        "",
        "Two **separate** causal questions:",
        "1. **Free-delivery fee waiver** (₹0 vs ₹25 at night only) — **randomised at the customer level** (`N = 42,000`, incl. zero-order customers).",
        "2. **Night delivery launch** (00:00–04:00 IST) — **NOT randomised** (16 night-enabled stores vs 12 day-only stores) → **Difference-in-Differences (DiD)**.",
        "",
        "---",
        "## Part 1: Fee Waiver Experiment (Customer-Level)",
        "",
        f"- **Assigned customers**: `42,000` (`{n_c:,}` `control`, `{n_t:,}` `free_delivery`).",
        f"- **Zero delivered orders in post-launch**: `{zero_all:,}` overall | `{zero_day:,}` day | `{zero_night:,}` night (all included in denominators!).",
        f"- **Conversion definition** *(no session data exists)*: `%` of assigned customers with `≥ 1` **delivered** order in the post-launch window (`2026-09-28` to `2026-11-22`).",
        "- **How fixed night store cost (`₹2,060,800.00`) is allocated to each group**:",
        f"  - **Preferred for causal comparison (`assigned share`)**: split evenly per assigned customer (`₹2,060,800 / 42,000 = ₹{fc_assigned_per_cust:.2f}` each). Because night stores remain open regardless of which group a customer is in, fixed store cost does *not* vary with treatment — so it cancels out cleanly in `T − C`.",
        f"  - **Shown for transparency (`order alloc`)**: spreading each store-night's `₹2,300` over delivered orders gives `free_delivery` a higher allocated store-cost share (`₹{fc_ord_t:.2f}/cust` vs `₹{fc_ord_c:.2f}/cust`) *purely because it placed more orders* — that penalises the winning arm and should NOT be used for causal incremental profit.",
        "",
        "### 1A. Randomisation & Balance Checks",
        f"- **Sample Ratio Mismatch (SRM)**: `{n_t:,}` vs `{n_c:,}` (`{rand_checks['srm']['share_free_delivery_pct']:.3f}%` treatment vs 50% expected); `χ² = {rand_checks['srm']['chi2']:.4f}`, **`p = {rand_checks['srm']['p_value']:.4f}`** → {'PASS (no SRM)' if rand_checks['srm']['pass_alpha_0_01'] else 'FAIL (SRM detected)'}.",
        f"- **City balance**: `χ² = {rand_checks['city_balance']['chi2']:.4f}` (`df={rand_checks['city_balance']['dof']}`), **`p = {rand_checks['city_balance']['p_value']:.4f}`** → {'PASS' if rand_checks['city_balance']['pass_alpha_0_05'] else 'IMBALANCE'}.",
        "",
        df_to_md(rand_checks["balance_table"], dec=4),
        "",
        "### 1B. Conversion Summary (Night, Day & Overall — ≥1 Delivered Order, No Session Data)",
        df_to_md(fmt_eff[fmt_eff["metric"].str.startswith("Conversion")][["segment", "method", "control", "treatment", "diff", "rel_pct", "ci_low", "ci_high", "p_raw", "q_bh_fdr", "p_bonferroni"]], dec=4),
        "",
        "### 1C. Full Treatment Effects (Night, Day & Overall)",
        df_to_md(fmt_eff[["segment", "metric", "method", "control", "treatment", "diff", "rel_pct", "ci_low", "ci_high", "p_raw", "q_bh_fdr", "p_bonferroni", "var_red_pct"]], dec=4),
        "",
        f"- **Total incremental CM (pre fixed cost) across the `{n_t:,}` treatment customers (CUPED)**: Night = **`₹{night_cm_eff * n_t:,.2f}`** (`₹{night_cm_eff:+.2f}/cust`), Overall = **`₹{overall_cm_eff * n_t:,.2f}`** (`₹{overall_cm_eff:+.2f}/cust`).",
        "",
        "### 1D. City Subgroup Check (Unadjusted Welch, Pre Fixed Cost)",
        df_to_md(city_sub_df, dec=4),
        "",
        "### 1D. Novelty Effect (Weekly Effects & Trend Tests)",
        df_to_md(novelty_df.round(4), dec=4),
        "",
        "**Linear trend tests (slope per experiment week):**",
    ]
    for k, v in trend_res.items():
        md.append(
            f"- `{k}`: W1–2 avg = `{v['w1_2_avg_diff']:+.4f}`, W7–8 avg = `{v['w7_8_avg_diff']:+.4f}` | "
            f"WLS slope = `{v['wls_slope_per_week']:+.5f}` (`p = {fmt_pvalue(v['wls_p_value'])}`) | "
            f"Clustered OLS slope = `{v['cluster_ols_slope_per_week']:+.5f}` (`p = {fmt_pvalue(v['cluster_ols_p_value'])}`)"
        )

    md += [
        "",
        "### 1E. How the Experiment Result Could Be Wrong (Threats to Validity)",
        "- **Interference / rider-supply spillover (SUTVA)**: Both arms share the same `240` riders and `16` night stores. Extra orders from `free_delivery` could slow down delivery times for `control`.",
        "- **Contamination / household sharing**: Same-city customers sharing addresses or phones could be assigned to opposite arms and route night orders through the `free_delivery` account.",
        "- **Short duration (8 weeks)**: Too short to capture long-term habit formation or churn after a fee change.",
        "- **Seasonality**: Post-launch (`2026-09-28` to `2026-11-22`) overlaps the Indian festive season (Navratri/Diwali period), so absolute demand and price sensitivity may differ in normal months.",
        "- **Daytime cannibalisation**: Measured directly above in `Day (06-00)` — check whether daytime orders/CM dropped while night rose.",
        "- **No session data**: Conversion is measured per *assigned customer*, not per *app visit* — cannot separate visit lift from checkout conversion lift.",
        "- **Refund lag boundary**: Every refund logs exactly `+6.0h` later, and our file ends `2026-11-23 05:03 IST` — so orders on `2026-11-22` after ~`23:03 IST` (~`1` hour of data) could still generate refunds after export cutoff (negligible, ~0.05% of post-launch orders).",
        "",
        "---",
        "## Part 2: Night Launch Effect — Difference-in-Differences (Non-Randomised)",
        "",
        "Comparing `16` night-enabled stores (`treat=1`) vs `12` day-only stores (`treat=0`), `8` weeks pre-launch (`W1–W8`) vs `8` weeks post-launch (`W9–W16`). Standard errors clustered by `store_id` (`28` stores).",
        "",
        "### 2A. 2×2 Means & DiD Estimates",
        df_to_md(did_df, dec=2),
        "",
        "### 2B. Pre-Launch Parallel-Trends Test (W1–W8)",
    ]
    for k, v in pt_res.items():
        md.append(
            f"- `{k}`: pre-trend slope diff = `{v['pre_trend_diff_slope']:+.4f}` (SE `{v['se']:.4f}`, **`p = {v['p_value']:.4f}`**) → "
            f"{'PASS (parallel)' if v['parallel_trends_ok_alpha_05'] else 'CONCERN (divergent pre-trend)'}"
        )

    md += [
        "",
        "### 2C. Weekly Difference (Treated − Control Stores)",
        df_to_md(es_df, dec=2),
        "",
        "### 2D. Limits of the Store-Level DiD",
        "- **Non-random store selection**: Zippto chose `16` specific stores (4 per city) for night delivery — likely higher-volume or better-located stores (check `ctrl_pre` vs `treat_pre` above!).",
        "- **Small cluster count (`28` stores)**: Store-clustered SEs can slightly under-cover confidence intervals when `G < 30`.",
        "- **Rider / demand spillover**: Night-enabled and day-only stores share the same city pool and customers; if night cannibalises nearby day-only stores, DiD *overstates* the launch gain.",
        "- **No fee-free counterfactual**: Post-launch night results blend `50%` `control` (`₹25`) and `50%` `free_delivery` (`₹0`) customers.",
        "- **Seasonality confound**: Any macro shock affecting high-volume stores differently during Oct–Nov festive weeks would bias DiD.",
    ]

    (REPORT_DIR / "phase4_experiment.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    run_phase4()
