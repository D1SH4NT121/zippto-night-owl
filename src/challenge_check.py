"""Reproducible stress-test / challenge checks for Phase 6 recommendation & CFO memo."""
from __future__ import annotations

import json
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"


def run_challenge_checks() -> dict:
    orders = pd.read_parquet(PROC / "orders_with_economics.parquet")
    ctrl_be = pd.read_csv(PROC / "phase2_city_breakeven_control_scaled.csv")
    sens = pd.read_csv(PROC / "phase2_sensitivity.csv")

    prim_cm = float(sens.loc[sens["is_primary"], "night_cm_post_per_deliv"].iloc[0])
    s1_delta = float(sens.loc[sens["scenario"].str.startswith("Sens 1:"), "night_cm_post_per_deliv"].iloc[0]) - prim_cm
    s2_delta = float(sens.loc[sens["scenario"].str.startswith("Sens 2:"), "night_cm_post_per_deliv"].iloc[0]) - prim_cm

    # Exact city-level control-order deltas under Sens 1 and Sens 2 (no approximation!)
    ss_start, ss_end = pd.Timestamp("2026-10-26"), pd.Timestamp("2026-11-22")
    night_ss_ctrl = orders[
        orders["is_night"]
        & (orders["order_date_ist"] >= ss_start)
        & (orders["order_date_ist"] <= ss_end)
        & (orders["experiment_group"] == "control")
    ].copy()
    exp_df = pd.read_parquet(PROC / "experiment_clean.parquet")
    cust_df = pd.read_parquet(PROC / "customers_clean.parquet")
    cc = exp_df.merge(cust_df[["customer_id", "city"]], on="customer_id")
    city_counts = cc.groupby(["city", "experiment_group"]).size().unstack(fill_value=0)

    sens_city_rows = []
    for city in sorted(orders["city"].unique()):
        n_ctrl = int(city_counts.loc[city, "control"])
        n_tot = int(city_counts.loc[city].sum())
        scale = n_tot / n_ctrl
        sub = night_ss_ctrl[night_ss_ctrl["city"] == city]
        deliv = sub[sub["is_delivered"]]
        canc = sub[sub["is_cancelled"]]
        fixed_4wk = 4 * 28 * 2300.0
        base_cm_pre = float(deliv["cm_pre_night_cost"].sum())
        s1_cost = float((canc["rider_cost"] + 7.0).sum())  # rider + pkg on cancelled orders
        # Sens 2 loses extra 78% of |refund_gmv| (since primary already loses 22%)
        s2_extra = float(0.78 * deliv["refund_gmv"].abs().sum())

        scaled_deliv = len(deliv) * scale
        for label, cm_pre_raw in [
            ("Primary", base_cm_pre),
            ("Sens 1 (cancelled cost)", base_cm_pre - s1_cost),
            ("Sens 2 (full refund lost)", base_cm_pre - s2_extra),
            ("Sens 1+2 (both)", base_cm_pre - s1_cost - s2_extra),
        ]:
            cm_pre_scaled = cm_pre_raw * scale
            cm_per_d = cm_pre_scaled / scaled_deliv
            prof = cm_pre_scaled - fixed_4wk
            be_sn = 2300.0 / cm_per_d
            sens_city_rows.append(
                {
                    "city": city,
                    "scenario": label,
                    "cm_pre_per_deliv": round(cm_per_d, 2),
                    "breakeven_per_sn": round(be_sn, 1),
                    "scaled_deliv_per_sn": round(scaled_deliv / (4 * 28), 2),
                    "profit_4wk_inr": round(prof, 2),
                    "breaks_even": bool(prof >= 0),
                }
            )
    sens_city_df = pd.DataFrame(sens_city_rows)
    sens_city_df.to_csv(PROC / "phase6_city_sensitivity_rs25.csv", index=False)

    # Consolidation math: 4 stores -> 2 hub stores/city in Gurugram & Hyderabad (W5-W8, control-scaled)
    ss = ctrl_be[ctrl_be["window"].str.startswith("Steady")]
    hub_rows = []
    for city in ["Gurugram", "Hyderabad"]:
        r = ss[ss["city"] == city].iloc[0]
        for n_hubs in [2, 1]:
            for ret in [1.0, 0.85, 0.70]:
                vol = r["scaled_night_deliv_orders"] * ret
                sn_hub = n_hubs * 28
                fixed_hub = sn_hub * 2300.0
                prof = vol * r["ctrl_cm_pre_per_deliv_inr"] - fixed_hub
                hub_rows.append(
                    {
                        "city": city,
                        "hub_stores": n_hubs,
                        "volume_retained_pct": int(ret * 100),
                        "deliv_per_hub_night": round(vol / sn_hub, 2),
                        "breakeven_per_hub_night": float(r["breakeven_deliv_per_store_night"]),
                        "fixed_cost_4wk_inr": round(fixed_hub, 2),
                        "projected_cm_post_4wk_inr": round(prof, 2),
                        "breaks_even": bool(prof >= 0),
                    }
                )
    hub_df = pd.DataFrame(hub_rows)
    hub_df.to_csv(PROC / "phase6_hub_consolidation.csv", index=False)

    # Break-even fee by city at W5-W8 control-scaled volume
    fee_city_rows = []
    for _, r in ss.iterrows():
        if r["city"] == "ALL 4 CITIES":
            continue
        ex_fee = float(r["ctrl_cm_pre_per_deliv_inr"]) - 25.0
        req_cm = 2300.0 / float(r["scaled_deliv_per_store_night"])
        fee_city_rows.append(
            {
                "city": r["city"],
                "scaled_deliv_per_sn": float(r["scaled_deliv_per_store_night"]),
                "ex_fee_cm_per_deliv": round(ex_fee, 2),
                "required_cm_per_deliv": round(req_cm, 2),
                "breakeven_fee_inr": round(req_cm - ex_fee, 2),
            }
        )
    fee_city_df = pd.DataFrame(fee_city_rows)
    fee_city_df.to_csv(PROC / "phase6_city_breakeven_fee.csv", index=False)

    # Store-level control-scaled W1-W8 check
    nd_c = orders[orders["is_night"] & orders["is_delivered"] & (orders["experiment_group"] == "control")]
    st_rows = []
    for (city, store_id), g in nd_c.groupby(["city", "store_id"]):
        n_ctrl = int(city_counts.loc[city, "control"])
        n_tot = int(city_counts.loc[city].sum())
        est_deliv = len(g) * (n_tot / n_ctrl)
        st_rows.append(
            {
                "city": city,
                "store_id": store_id,
                "ctrl_deliv_8wk": len(g),
                "scaled_deliv_per_sn_8wk": round(est_deliv / 56, 2),
            }
        )
    st_df = pd.DataFrame(st_rows)
    st_df.to_csv(PROC / "phase6_store_control_scaled.csv", index=False)

    # Print summary
    print("=== 1. SENSITIVITY AT Rs 25 (W5-W8 STEADY STATE, CONTROL-SCALED) ===")
    print(sens_city_df.to_string(index=False))
    print("\n=== 2. HUB CONSOLIDATION (GUR & HYD, W5-W8) ===")
    print(hub_df.to_string(index=False))
    print("\n=== 3. BREAK-EVEN FEE BY CITY (W5-W8 CONTROL-SCALED VOL) ===")
    print(fee_city_df.to_string(index=False))
    print("\n=== 4. STORE-LEVEL CONTROL-SCALED VOL (W1-W8) ===")
    print(st_df.to_string(index=False))

    # Weekly control trend
    nd_c_wk = nd_c.copy()
    nd_c_wk["exp_wk"] = nd_c_wk["week_num"] - 8
    ctrl_wk = nd_c_wk.groupby("exp_wk").size().to_dict()
    print("\n=== 5. CONTROL NIGHT DELIVERED ORDERS BY WEEK (W1-W8) ===")
    print(ctrl_wk)

    out = {
        "s1_delta_overall_night": round(s1_delta, 2),
        "s2_delta_overall_night": round(s2_delta, 2),
        "ctrl_weekly_deliv": {int(k): int(v) for k, v in ctrl_wk.items()},
    }
    (PROC / "phase6_challenge_summary.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    return out


if __name__ == "__main__":
    run_challenge_checks()
