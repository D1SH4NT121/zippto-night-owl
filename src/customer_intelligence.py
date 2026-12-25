"""Bonus 1 (Phase 5): Night customer intelligence, adoption cohorts & daytime purchasing analysis.

Core question: Do customers who use night delivery subsequently purchase more during daytime?

Key methodological safeguards:
  - Comparable follow-up windows (7d, 14d, 28d) with strict right-censoring (incomplete windows excluded from denominators).
  - Separates ANY repeat order from repeat NIGHT orders.
  - Cross-daypart analysis compares identical 28-day before vs after windows around night adoption.
  - Matches night adopters against non-night customers by city, tenure quartile, and pre-launch daytime order bin
    to reduce selection bias, while explicitly flagging remaining unobservable confounding.
  - Cross-checks observational results against the RANDOMISED fee-waiver experiment's daytime outcomes.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"
SEED = 42


def run_customer_intelligence() -> dict:
    PROC.mkdir(parents=True, exist_ok=True)
    orders = pd.read_parquet(PROC / "orders_with_economics.parquet")
    customers = pd.read_parquet(PROC / "customers_clean.parquet")
    exp = pd.read_parquet(PROC / "experiment_clean.parquet")
    eff = pd.read_csv(PROC / "phase4_experiment_effects.csv")

    deliv = orders[orders["is_delivered"]].copy()
    deliv["order_date_ist"] = pd.to_datetime(deliv["order_date_ist"])
    data_end = deliv["order_date_ist"].max()  # 2026-11-22
    launch_dt = pd.Timestamp("2026-09-28")

    # Base customer table (42,000)
    base = exp[["customer_id", "experiment_group"]].merge(
        customers[["customer_id", "city", "signup_date"]], on="customer_id", how="left", validate="one_to_one"
    )
    base["tenure_days"] = (launch_dt - pd.to_datetime(base["signup_date"])).dt.days

    # 1. Adoption funnel (assigned -> post active -> post night adopter -> 2+ night orders -> 3+ night orders)
    post_d = deliv[deliv["is_post_launch"]]
    post_all_cnt = post_d.groupby("customer_id").size().rename("post_all_n")
    post_night_cnt = post_d[post_d["is_night"]].groupby("customer_id").size().rename("post_night_n")
    base = base.merge(post_all_cnt, on="customer_id", how="left").merge(post_night_cnt, on="customer_id", how="left")
    base["post_all_n"] = base["post_all_n"].fillna(0).astype(int)
    base["post_night_n"] = base["post_night_n"].fillna(0).astype(int)

    n_total = len(base)
    funnel = pd.DataFrame([
        {"stage": "Assigned customers", "customers": n_total, "pct_of_assigned": 100.0},
        {"stage": "Active post-launch (≥1 delivered order)", "customers": int((base["post_all_n"] >= 1).sum()), "pct_of_assigned": round(100.0 * (base["post_all_n"] >= 1).mean(), 2)},
        {"stage": "Night adopters (≥1 delivered night order)", "customers": int((base["post_night_n"] >= 1).sum()), "pct_of_assigned": round(100.0 * (base["post_night_n"] >= 1).mean(), 2)},
        {"stage": "Repeat night users (≥2 delivered night orders)", "customers": int((base["post_night_n"] >= 2).sum()), "pct_of_assigned": round(100.0 * (base["post_night_n"] >= 2).mean(), 2)},
        {"stage": "Frequent night users (≥4 delivered night orders)", "customers": int((base["post_night_n"] >= 4).sum()), "pct_of_assigned": round(100.0 * (base["post_night_n"] >= 4).mean(), 2)},
    ])
    funnel.to_csv(PROC / "bonus1_adoption_funnel.csv", index=False)

    # 2. Night repeat frequency distribution (among adopters)
    adopters_n = base.loc[base["post_night_n"] >= 1, "post_night_n"].copy()
    freq_bucket = pd.cut(adopters_n, bins=[0, 1, 2, 3, 5, 1000], labels=["1 order", "2 orders", "3 orders", "4–5 orders", "6+ orders"])
    freq_dist = (
        freq_bucket.value_counts()
        .sort_index()
        .rename_axis("night_orders_bucket")
        .reset_index(name="customers")
    )
    freq_dist["pct_of_adopters"] = (freq_dist["customers"] / len(adopters_n) * 100.0).round(2)
    freq_dist.to_csv(PROC / "bonus1_night_freq_dist.csv", index=False)

    # 3. Night-adoption cohorts with right-censoring handled for 7d, 14d, 28d windows
    night_d = deliv[deliv["is_night"]].copy()
    first_night = night_d.groupby("customer_id")["order_date_ist"].min().rename("first_night_date").reset_index()
    first_night["cohort_week"] = ((first_night["first_night_date"] - launch_dt).dt.days // 7) + 1
    first_night["cohort_label"] = "Launch W" + first_night["cohort_week"].astype(str)

    # Join all subsequent delivered orders after first_night_date (strictly > first_night_date OR same day different order)
    # Count orders strictly in (first_night_date, first_night_date + window_days]
    d_sub = deliv[["customer_id", "order_date_ist", "is_night"]].merge(first_night[["customer_id", "first_night_date"]], on="customer_id", how="inner")
    d_sub["days_since"] = (d_sub["order_date_ist"] - d_sub["first_night_date"]).dt.days
    # Exclude day 0 first night order from repeat check (use days 1..W for clean comparable follow-up!)
    after_d = d_sub[d_sub["days_since"] >= 1]

    cohort_rows = []
    for wk in sorted(first_night["cohort_week"].unique()):
        cg = first_night[first_night["cohort_week"] == wk]
        c_ids = set(cg["customer_id"])
        row: dict = {
            "cohort_week": int(wk),
            "cohort_label": f"Launch W{int(wk)}",
            "cohort_start": str(cg["first_night_date"].min().date()),
            "adopters": len(cg),
        }
        for w in [7, 14, 28]:
            # Only customers with COMPLETE follow-up (first_night_date + w <= data_end)
            eligible = cg[cg["first_night_date"] + pd.Timedelta(days=w) <= data_end]
            n_elig = len(eligible)
            row[f"elig_{w}d"] = n_elig
            if n_elig == 0:
                row[f"any_repeat_{w}d_pct"] = None
                row[f"night_repeat_{w}d_pct"] = None
                continue
            elig_ids = set(eligible["customer_id"])
            aw = after_d[(after_d["customer_id"].isin(elig_ids)) & (after_d["days_since"] <= w)]
            any_rep = aw["customer_id"].nunique()
            ngt_rep = aw.loc[aw["is_night"], "customer_id"].nunique()
            row[f"any_repeat_{w}d_pct"] = round(any_rep / n_elig * 100.0, 2)
            row[f"night_repeat_{w}d_pct"] = round(ngt_rep / n_elig * 100.0, 2)
        cohort_rows.append(row)
    cohort_df = pd.DataFrame(cohort_rows)
    cohort_df.to_csv(PROC / "bonus1_cohorts.csv", index=False)

    # 4. Cross-daypart analysis: adoption-week **risk-set matched DiD** (eliminates festive anchor mismatch & look-ahead bias!)
    #    For each full-28d adoption cohort week wk in {1, 2, 3, 4}:
    #      - Treated = adopters whose first_night_date is inside week wk (full 28d before & 28d after available).
    #      - Risk-set controls = customers with ZERO delivered night orders on or before the end of week wk
    #        (no future conditioning / no immortal-time bias — strictly defined at week wk!).
    #      - Both groups evaluated on the EXACT SAME 28-day pre [anchor_wk - 28, anchor_wk - 1]
    #        and post [anchor_wk, anchor_wk + 27] calendar windows, stratified on city × tenure_q × pre_bin.
    cutoff_dt = data_end - pd.Timedelta(days=28)
    ad_28 = first_night[first_night["first_night_date"] <= cutoff_dt].copy()
    ad_28 = ad_28.merge(base[["customer_id", "city", "tenure_days", "experiment_group"]], on="customer_id", how="left")

    day_d = deliv[~deliv["is_night"]][["customer_id", "order_date_ist", "cm_pre_night_cost", "gmv"]].copy()
    ad_day = day_d.merge(ad_28[["customer_id", "first_night_date"]], on="customer_id", how="inner")
    ad_day["days_rel"] = (ad_day["order_date_ist"] - ad_day["first_night_date"]).dt.days
    pre_28_raw = ad_day[(ad_day["days_rel"] >= -28) & (ad_day["days_rel"] <= -1)].groupby("customer_id").agg(day_pre_orders=("order_date_ist", "count"))
    post_28_raw = ad_day[(ad_day["days_rel"] >= 0) & (ad_day["days_rel"] <= 27)].groupby("customer_id").agg(day_post_orders=("order_date_ist", "count"))
    ad_28_raw = ad_28.merge(pre_28_raw, on="customer_id", how="left").merge(post_28_raw, on="customer_id", how="left").fillna(0.0)
    ad_28_raw["day_order_delta"] = ad_28_raw["day_post_orders"] - ad_28_raw["day_pre_orders"]
    ad_pre_o = float(ad_28_raw["day_pre_orders"].mean())
    ad_post_o = float(ad_28_raw["day_post_orders"].mean())

    t_edges = [-1, float(base["tenure_days"].quantile(0.25)), float(base["tenure_days"].quantile(0.50)), float(base["tenure_days"].quantile(0.75)), 10_000]
    first_night_map = first_night.set_index("customer_id")["first_night_date"]
    base_risk = base[["customer_id", "city", "tenure_days"]].copy()
    base_risk["first_night_date"] = base_risk["customer_id"].map(first_night_map)
    base_risk["tenure_q"] = pd.cut(base_risk["tenure_days"], bins=t_edges, labels=["Q1", "Q2", "Q3", "Q4"]).astype(str)

    cohort_att_rows = []
    tot_w_ad = 0
    pooled_ad_o = pooled_nn_o = pooled_att_o = pooled_var_o = 0.0
    pooled_ad_cm = pooled_nn_cm = pooled_att_cm = pooled_var_cm = 0.0
    total_cov_num = 0.0
    total_strata_used = set()
    rs_anchors: dict[str, str] = {}

    for wk in sorted(ad_28["cohort_week"].unique()):
        wk_start = launch_dt + pd.Timedelta(days=int(wk - 1) * 7)
        wk_end = wk_start + pd.Timedelta(days=6)
        trt_wk = ad_28[ad_28["cohort_week"] == wk].copy()
        anchor_wk = trt_wk["first_night_date"].median().normalize()
        rs_anchors[f"Launch W{int(wk)}"] = str(anchor_wk.date())

        # Strict risk-set at end of adoption week wk: no night order on or before wk_end
        rs_ids = set(base_risk.loc[base_risk["first_night_date"].isna() | (base_risk["first_night_date"] > wk_end), "customer_id"])
        trt_ids = set(trt_wk["customer_id"])
        eval_ids = trt_ids | rs_ids

        # Exact identical calendar 28-day pre/post windows around anchor_wk for BOTH groups!
        d_wk = day_d[day_d["customer_id"].isin(eval_ids)].copy()
        d_wk["days_rel"] = (d_wk["order_date_ist"] - anchor_wk).dt.days
        p_pre = d_wk[(d_wk["days_rel"] >= -28) & (d_wk["days_rel"] <= -1)].groupby("customer_id").agg(pre_ord=("order_date_ist", "count"), pre_cm=("cm_pre_night_cost", "sum"))
        p_post = d_wk[(d_wk["days_rel"] >= 0) & (d_wk["days_rel"] <= 27)].groupby("customer_id").agg(post_ord=("order_date_ist", "count"), post_cm=("cm_pre_night_cost", "sum"))

        pop = base_risk[base_risk["customer_id"].isin(eval_ids)][["customer_id", "city", "tenure_q"]].copy()
        pop["is_trt"] = pop["customer_id"].isin(trt_ids)
        pop = pop.merge(p_pre, on="customer_id", how="left").merge(p_post, on="customer_id", how="left")
        for col in ("pre_ord", "pre_cm", "post_ord", "post_cm"):
            pop[col] = pop[col].fillna(0.0)
        pop["d_ord"] = pop["post_ord"] - pop["pre_ord"]
        pop["d_cm"] = pop["post_cm"] - pop["pre_cm"]
        pop["pre_bin"] = np.where(pop["pre_ord"] >= 3, "3+", pop["pre_ord"].astype(int).astype(str))
        pop["stratum"] = pop["city"].astype(str) + "|" + pop["tenure_q"] + "|" + pop["pre_bin"]

        ad_w_df = pop[pop["is_trt"]]
        nn_w_df = pop[~pop["is_trt"]]
        ad_wt = ad_w_df["stratum"].value_counts(normalize=True)
        nn_st = nn_w_df.groupby("stratum").agg(d_ord=("d_ord", "mean"), v_ord=("d_ord", "var"), d_cm=("d_cm", "mean"), v_cm=("d_cm", "var"), n=("customer_id", "count"))
        ad_st = ad_w_df.groupby("stratum").agg(d_ord=("d_ord", "mean"), v_ord=("d_ord", "var"), d_cm=("d_cm", "mean"), v_cm=("d_cm", "var"), n=("customer_id", "count"))
        common = sorted(set(ad_wt.index) & set(nn_st.index))
        total_strata_used.update(common)
        ws = float(ad_wt.loc[common].sum())
        wn = ad_wt.loc[common] / ws

        adm_o = float((wn * ad_st.loc[common, "d_ord"]).sum())
        nnm_o = float((wn * nn_st.loc[common, "d_ord"]).sum())
        att_o_w = adm_o - nnm_o
        var_o_w = float(((wn ** 2) * (ad_st.loc[common, "v_ord"].fillna(0) / ad_st.loc[common, "n"] + nn_st.loc[common, "v_ord"].fillna(0) / nn_st.loc[common, "n"])).sum())

        adm_c = float((wn * ad_st.loc[common, "d_cm"]).sum())
        nnm_c = float((wn * nn_st.loc[common, "d_cm"]).sum())
        att_c_w = adm_c - nnm_c
        var_c_w = float(((wn ** 2) * (ad_st.loc[common, "v_cm"].fillna(0) / ad_st.loc[common, "n"] + nn_st.loc[common, "v_cm"].fillna(0) / nn_st.loc[common, "n"])).sum())

        nw = len(ad_w_df)
        tot_w_ad += nw
        total_cov_num += nw * ws
        cohort_att_rows.append({
            "cohort_label": f"Launch W{int(wk)}", "anchor_date": str(anchor_wk.date()),
            "adopters": nw, "risk_set_controls": len(nn_w_df), "stratum_coverage_pct": round(ws * 100.0, 2),
            "adopters_delta_ord": round(adm_o, 4), "risk_set_delta_ord": round(nnm_o, 4),
            "att_ord": round(att_o_w, 4), "se_ord": round(math.sqrt(max(var_o_w, 0.0)), 4),
            "att_cm": round(att_c_w, 2), "se_cm": round(math.sqrt(max(var_c_w, 0.0)), 2),
        })
        pooled_ad_o += nw * adm_o; pooled_nn_o += nw * nnm_o; pooled_att_o += nw * att_o_w; pooled_var_o += (nw ** 2) * var_o_w
        pooled_ad_cm += nw * adm_c; pooled_nn_cm += nw * nnm_c; pooled_att_cm += nw * att_c_w; pooled_var_cm += (nw ** 2) * var_c_w

    pd.DataFrame(cohort_att_rows).to_csv(PROC / "bonus1_risk_set_cohorts.csv", index=False)

    ad_del_o_m = pooled_ad_o / tot_w_ad
    nn_del_o_m = pooled_nn_o / tot_w_ad
    att_o = pooled_att_o / tot_w_ad
    att_o_se = math.sqrt(max(pooled_var_o / (tot_w_ad ** 2), 0.0))

    ad_del_cm_m = pooled_ad_cm / tot_w_ad
    nn_del_cm_m = pooled_nn_cm / tot_w_ad
    att_cm = pooled_att_cm / tot_w_ad
    att_cm_se = math.sqrt(max(pooled_var_cm / (tot_w_ad ** 2), 0.0))

    w_sum = total_cov_num / tot_w_ad
    common_strata = sorted(total_strata_used)
    anchor_dt = pd.Timestamp(list(rs_anchors.values())[0])
    non_night = base[base["post_night_n"] == 0]
    p_att_o = float(2.0 * (1.0 - stats.norm.cdf(abs(att_o / att_o_se)))) if att_o_se > 0 else 1.0
    p_att_cm = float(2.0 * (1.0 - stats.norm.cdf(abs(att_cm / att_cm_se)))) if att_cm_se > 0 else 1.0

    # Unadjusted before/after comparison on adopters
    cross_rows = [
        {
            "method": "Night adopters (raw 28d before vs after)",
            "metric": "Daytime delivered orders / 28d",
            "group_a_label": "28d before",
            "group_a_mean": round(ad_pre_o, 4),
            "group_b_label": "28d after",
            "group_b_mean": round(ad_post_o, 4),
            "diff": round(ad_post_o - ad_pre_o, 4),
            "ci_low": round((ad_post_o - ad_pre_o) - 1.96 * float(ad_28_raw["day_order_delta"].std(ddof=1) / math.sqrt(len(ad_28_raw))), 4),
            "ci_high": round((ad_post_o - ad_pre_o) + 1.96 * float(ad_28_raw["day_order_delta"].std(ddof=1) / math.sqrt(len(ad_28_raw))), 4),
            "p_value": float(stats.ttest_1samp(ad_28_raw["day_order_delta"], 0.0).pvalue),
            "evidence_type": "Observational (before/after)",
        },
        {
            "method": "Stratified matched DiD (risk-set by adoption week)",
            "metric": "Daytime orders 28d change (adopters vs risk-set)",
            "group_a_label": "Risk-set Δ",
            "group_a_mean": round(nn_del_o_m, 4),
            "group_b_label": "Adopters Δ",
            "group_b_mean": round(ad_del_o_m, 4),
            "diff": round(att_o, 4),
            "ci_low": round(att_o - 1.96 * att_o_se, 4),
            "ci_high": round(att_o + 1.96 * att_o_se, 4),
            "p_value": p_att_o,
            "evidence_type": "Observational (risk-set matched)",
        },
        {
            "method": "Stratified matched DiD (risk-set by adoption week)",
            "metric": "Daytime CM 28d change (₹, adopters vs risk-set)",
            "group_a_label": "Risk-set Δ",
            "group_a_mean": round(nn_del_cm_m, 2),
            "group_b_label": "Adopters Δ",
            "group_b_mean": round(ad_del_cm_m, 2),
            "diff": round(att_cm, 2),
            "ci_low": round(att_cm - 1.96 * att_cm_se, 2),
            "ci_high": round(att_cm + 1.96 * att_cm_se, 2),
            "p_value": p_att_cm,
            "evidence_type": "Observational (risk-set matched)",
        },
    ]

    # Add randomized experiment daytime outcomes as complementary CAUSAL benchmark
    rct_day_ord = eff[(eff["segment"] == "Day (06-00)") & (eff["metric"] == "Delivered orders / assigned cust") & (eff["method"].str.startswith("CUPED"))].iloc[0]
    rct_day_cm = eff[(eff["segment"] == "Day (06-00)") & (eff["metric"] == "CM / assigned cust (Rs)") & (eff["method"].str.startswith("CUPED"))].iloc[0]
    cross_rows.extend([
        {
            "method": "Randomised fee experiment (CUPED, 56d post-launch)",
            "metric": "Daytime delivered orders / assigned cust",
            "group_a_label": "Control (₹25)",
            "group_a_mean": round(float(rct_day_ord["control"]), 4),
            "group_b_label": "Free delivery (₹0)",
            "group_b_mean": round(float(rct_day_ord["treatment"]), 4),
            "diff": round(float(rct_day_ord["diff"]), 4),
            "ci_low": round(float(rct_day_ord["ci_low"]), 4),
            "ci_high": round(float(rct_day_ord["ci_high"]), 4),
            "p_value": float(rct_day_ord["p_raw"]),
            "evidence_type": "Causal (RCT fee nudge)",
        },
        {
            "method": "Randomised fee experiment (CUPED, 56d post-launch)",
            "metric": "Daytime CM / assigned cust (₹)",
            "group_a_label": "Control (₹25)",
            "group_a_mean": round(float(rct_day_cm["control"]), 2),
            "group_b_label": "Free delivery (₹0)",
            "group_b_mean": round(float(rct_day_cm["treatment"]), 2),
            "diff": round(float(rct_day_cm["diff"]), 2),
            "ci_low": round(float(rct_day_cm["ci_low"]), 2),
            "ci_high": round(float(rct_day_cm["ci_high"]), 2),
            "p_value": float(rct_day_cm["p_raw"]),
            "evidence_type": "Causal (RCT fee nudge; Bonf p=0.18)",
        },
    ])
    cross_df = pd.DataFrame(cross_rows)
    cross_df.to_csv(PROC / "bonus1_cross_daypart.csv", index=False)

    # 5. Customer-level contribution summary (Night Adopters vs Non-Night Customers, aggregated only!)
    post_cm_cust = post_d.groupby("customer_id").agg(
        post_day_cm=("cm_pre_night_cost", lambda s: s[~post_d.loc[s.index, "is_night"]].sum()),
        post_night_cm_pre=("cm_pre_night_cost", lambda s: s[post_d.loc[s.index, "is_night"]].sum()),
        post_all_cm_pre=("cm_pre_night_cost", "sum"),
        post_day_orders=("order_id", lambda s: (~post_d.loc[s.index, "is_night"]).sum()),
    )
    seg = base.merge(post_cm_cust, on="customer_id", how="left").fillna(0.0)
    seg["segment"] = np.where(seg["post_night_n"] >= 1, "Night adopter (≥1 night)", "Non-night customer")
    cust_sum = (
        seg.groupby("segment")
        .agg(
            customers=("customer_id", "count"),
            avg_tenure_days=("tenure_days", "mean"),
            avg_post_day_orders=("post_day_orders", "mean"),
            avg_post_night_orders=("post_night_n", "mean"),
            avg_post_day_cm=("post_day_cm", "mean"),
            avg_post_night_cm_pre=("post_night_cm_pre", "mean"),
            avg_post_all_cm_pre=("post_all_cm_pre", "mean"),
            total_post_all_cm_pre=("post_all_cm_pre", "sum"),
        )
        .reset_index()
    )
    for c in ["avg_tenure_days", "avg_post_day_orders", "avg_post_night_orders", "avg_post_day_cm", "avg_post_night_cm_pre", "avg_post_all_cm_pre", "total_post_all_cm_pre"]:
        cust_sum[c] = cust_sum[c].round(2)
    cust_sum.to_csv(PROC / "bonus1_customer_summary.csv", index=False)

    summary = {
        "data_end_date": str(data_end.date()),
        "cohort_28d_cutoff": str(cutoff_dt.date()),
        "matching_method": "Adoption-week risk-set matched DiD (Launch W1–W4; controls have zero night orders on or before week end).",
        "matched_anchor_date": ", ".join(f"{k}: {v}" for k, v in rs_anchors.items()),
        "risk_set_anchors": rs_anchors,
        "n_adopters_total": int((base["post_night_n"] >= 1).sum()),
        "n_adopters_with_full_28d": int(tot_w_ad),
        "n_non_night_pool": int(len(non_night)),
        "matched_strata_count": int(len(common_strata)),
        "stratum_coverage_pct": round(w_sum * 100.0, 2),
        "observational_att_day_orders_28d": round(att_o, 4),
        "observational_att_day_orders_p": round(p_att_o, 4),
        "observational_att_day_cm_28d": round(att_cm, 2),
        "observational_att_day_cm_p": round(p_att_cm, 4),
        "note": "Risk-set matched DiD eliminates festive anchor mismatch & look-ahead bias by evaluating each adoption week on identical calendar 28d windows, but CANNOT rule out unobservable confounding. Use the RCT daytime result alongside it.",
    }
    (PROC / "bonus1_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    print("=== Bonus 1: Customer Adoption Funnel ===")
    print(funnel.to_string(index=False))
    print("\n=== Bonus 1: Cross-Daypart Summary ===")
    print(cross_df[["metric", "group_a_mean", "group_b_mean", "diff", "ci_low", "ci_high", "p_value", "evidence_type"]].to_string(index=False))
    print("\n=== Bonus 1: Cohorts (7d / 14d / 28d) ===")
    print(cohort_df[["cohort_label", "adopters", "elig_7d", "night_repeat_7d_pct", "elig_14d", "night_repeat_14d_pct", "elig_28d", "night_repeat_28d_pct"]].to_string(index=False))
    return summary


if __name__ == "__main__":
    run_customer_intelligence()
