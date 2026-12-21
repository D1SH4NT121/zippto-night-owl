"""Comprehensive raw data audit for Zippto Night Owl (Phase 1)."""
from __future__ import annotations

import json
from pathlib import Path
import numpy as np
import pandas as pd

RAW = Path("data/raw")

CITY_MAP = {
    "Bengaluru": "Bengaluru",
    "bengaluru ": "Bengaluru",
    "Bangalore": "Bengaluru",
    "BLR": "Bengaluru",
    "Mumbai": "Mumbai",
    "mumbai": "Mumbai",
    "Bombay": "Mumbai",
    "Gurugram": "Gurugram",
    "gurugram": "Gurugram",
    "Gurgaon": "Gurugram",
    "Hyderabad": "Hyderabad",
    "hyderabad ": "Hyderabad",
    "Hyd": "Hyderabad",
}

def section(title: str) -> None:
    print("\n" + "=" * 80)
    print(title)
    print("=" * 80)

def parse_to_ist(df: pd.DataFrame, col: str = "created_at") -> pd.Series:
    s = df[col].str.strip()
    is_utc = s.str.endswith("Z")
    out = pd.Series(pd.NaT, index=df.index, dtype="datetime64[ns, Asia/Kolkata]")
    if is_utc.any():
        out.loc[is_utc] = pd.to_datetime(s[is_utc], utc=True, format="mixed").dt.tz_convert("Asia/Kolkata")
    if (~is_utc).any():
        out.loc[~is_utc] = pd.to_datetime(s[~is_utc], format="mixed").dt.tz_localize("Asia/Kolkata")
    return out

def main() -> None:
    orders_raw = pd.read_csv(RAW / "orders.csv", dtype=str, keep_default_na=False)
    customers = pd.read_csv(RAW / "customers.csv", dtype=str, keep_default_na=False)
    exp = pd.read_csv(RAW / "experiment_assignment.csv", dtype=str, keep_default_na=False)
    stores = pd.read_csv(RAW / "stores.csv", dtype=str, keep_default_na=False)
    riders = pd.read_csv(RAW / "riders.csv", dtype=str, keep_default_na=False)
    cost_hour = pd.read_csv(RAW / "cost_rider_by_hour.csv")
    cost_sheet = json.loads((RAW / "cost_sheet.json").read_text())

    section("1. EXACT DUPLICATES & CROSS-SOURCE DUPLICATES")
    print("Raw rows:", len(orders_raw))
    raw_gmv_sum = pd.to_numeric(orders_raw["gmv"]).sum()
    print(f"Raw GMV sum: {raw_gmv_sum:,.2f}")
    exact_dups_mask = orders_raw.duplicated(keep="first")
    print("Exact duplicate rows (extra):", exact_dups_mask.sum())
    print("Exact duplicate GMV:", f"{pd.to_numeric(orders_raw.loc[exact_dups_mask, 'gmv']).sum():,.2f}")
    print("Exact duplicate order_ids ending -R:", orders_raw.loc[exact_dups_mask, "order_id"].str.endswith("-R").sum())
    print("Exact duplicate test rows:", orders_raw.loc[exact_dups_mask, "is_test"].eq("True").sum())

    o = orders_raw.drop_duplicates(keep="first").copy()
    o["gmv_num"] = pd.to_numeric(o["gmv"])
    o["disc_num"] = pd.to_numeric(o["discount"])
    o["fee_num"] = pd.to_numeric(o["delivery_fee"])
    o["prom_num"] = pd.to_numeric(o["promised_minutes"])
    o["deliv_num"] = pd.to_numeric(o["delivered_minutes"], errors="coerce")

    id_counts = o["order_id"].value_counts()
    dup_ids = id_counts[id_counts > 1].index
    o_dups = o[o["order_id"].isin(dup_ids)].sort_values(["order_id", "source_system"])
    print("After exact dedup rows:", len(o), "unique order_id:", o["order_id"].nunique())
    print("Dup order_id count:", len(dup_ids), "rows:", len(o_dups))
    print("Dup order_id sources pattern:", o_dups.groupby("order_id")["source_system"].apply(lambda s: tuple(sorted(s))).value_counts().to_dict())
    print("Dup order_id ending -R:", o_dups["order_id"].str.endswith("-R").sum())
    print("Dup order_id is_test=True:", o_dups["is_test"].eq("True").sum())
    print("Dup order_id GMV sum (both rows):", f"{o_dups['gmv_num'].sum():,.2f}", "half:", f"{o_dups['gmv_num'].sum()/2:,.2f}")
    diff_cols = {c: int((o_dups.groupby("order_id")[c].nunique() > 1).sum()) for c in orders_raw.columns if c != "order_id"}
    print("Columns differing across dup order_id pairs:", diff_cols)

    section("2. TIMESTAMP FORMATS & TIMEZONE CONVERSION")
    has_z = o["created_at"].str.endswith("Z")
    print("created_at endsWith Z vs source_system:")
    print(pd.crosstab(o["source_system"], has_z.rename("ends_Z")))
    for src in sorted(o["source_system"].unique()):
        sub = o.loc[o["source_system"] == src, "created_at"]
        print(f"  {src}: len_counts={sub.str.len().value_counts().to_dict()}, samples={sub.head(3).tolist()}")

    o["created_ist"] = parse_to_ist(o, "created_at")
    print("Unparseable created_at:", o["created_ist"].isna().sum())
    print("created_ist range:", o["created_ist"].min(), "to", o["created_ist"].max())

    # Verify cross-source timestamps match after IST conversion
    piv = o[o["order_id"].isin(dup_ids)].pivot_table(index="order_id", columns="source_system", values="created_ist", aggfunc="first")
    diff_sec = (piv["app"] - piv["legacy_pos"]).dt.total_seconds()
    print("Dup pair IST timestamp diff (app - legacy_pos) seconds:")
    print("  min:", diff_sec.min(), "max:", diff_sec.max(), "exact_0:", (diff_sec == 0).sum(), "non_zero:", (diff_sec != 0).sum())
    if (diff_sec != 0).any():
        print("  top diff values:", diff_sec.value_counts().head(10).to_dict())

    # Also check raw hour distribution by source_system after IST conversion (sanity check TZ conversion!)
    o["hour_ist"] = o["created_ist"].dt.hour
    o["raw_hour"] = pd.to_numeric(o["created_at"].str.slice(11, 13))
    print("\nRaw hour vs IST hour share for legacy_pos vs app (0-5 IST):")
    print("  app IST hours 0..5 counts:", o.loc[(o["source_system"] == "app") & (o["hour_ist"] < 6), "hour_ist"].value_counts().sort_index().to_dict())
    print("  legacy_pos IST hours 0..5 counts:", o.loc[(o["source_system"] == "legacy_pos") & (o["hour_ist"] < 6), "hour_ist"].value_counts().sort_index().to_dict())
    print("  dup order_id date range IST:", o.loc[o["order_id"].isin(dup_ids), "created_ist"].min(), "to", o.loc[o["order_id"].isin(dup_ids), "created_ist"].max())

    # Verify city normalization matches across duplicate pairs
    o["city_clean"] = o["city"].map(CITY_MAP)
    print("\nUnmapped cities:", o["city_clean"].isna().sum())
    print("City raw -> clean counts:")
    print(o.groupby(["city_clean", "city"]).size().to_string())
    piv_city = o[o["order_id"].isin(dup_ids)].groupby("order_id")["city_clean"].nunique()
    print("Dup pairs with >1 city AFTER normalization:", (piv_city > 1).sum())

    # Deduplicate cross-source (keep 'app')
    o = o.sort_values(["order_id", "source_system"])  # 'app' < 'legacy_pos'
    o_uniq = o.drop_duplicates(subset=["order_id"], keep="first").copy()
    print("\nAfter cross-source dedup rows:", len(o_uniq), "unique order_id:", o_uniq["order_id"].nunique())

    section("3. TEST ROWS")
    flag_t = o_uniq["is_test"].eq("True")
    starts_t = o_uniq["order_id"].str.startswith("T")
    c_qa = o_uniq["customer_id"].str.contains("TEST|QA", case=False, na=False)
    print("Cross-tab (is_test, starts_T, customer TEST/QA) AFTER dedup:")
    print(pd.crosstab([flag_t.rename("is_test"), starts_t.rename("starts_T")], c_qa.rename("cust_qa")))
    print("Any test rows in raw orders (before exact dedup)?", orders_raw["is_test"].eq("True").sum())
    print("Test rows status:", o_uniq.loc[flag_t, "status"].value_counts().to_dict())
    print("Test rows GMV sum:", f"{o_uniq.loc[flag_t, 'gmv_num'].sum():,.2f}")
    print("Test rows date range:", o_uniq.loc[flag_t, "created_ist"].min(), "to", o_uniq.loc[flag_t, "created_ist"].max())
    print("Test rows cities:", o_uniq.loc[flag_t, "city_clean"].value_counts().to_dict())
    print("Test rows unique customer_id:", o_uniq.loc[flag_t, "customer_id"].value_counts().to_dict())
    print("Test customer_ids in customers.csv:", o_uniq.loc[flag_t, "customer_id"].isin(customers["customer_id"]).sum())
    print("Test store_ids in stores.csv:", o_uniq.loc[flag_t, "store_id"].isin(stores["store_id"]).sum())
    print("Test rider_ids in riders.csv:", o_uniq.loc[flag_t, "rider_id"].isin(riders["rider_id"]).sum())
    print("Test order_ids with -R:", o_uniq.loc[flag_t, "order_id"].str.endswith("-R").sum())

    # Remove test rows for subsequent checks
    nt = o_uniq[~flag_t].copy()
    print("Rows after removing test rows:", len(nt))

    section("4. REFUNDS AUDIT")
    is_ref = nt["order_id"].str.endswith("-R")
    ref = nt[is_ref].copy()
    non_ref = nt[~is_ref].copy()
    print("Refund rows (-R):", len(ref), "GMV sum:", f"{ref['gmv_num'].sum():,.2f}")
    print("Negative GMV in non-refund rows:", (non_ref["gmv_num"] < 0).sum())
    print("Positive/zero GMV in refund rows:", (ref["gmv_num"] >= 0).sum())
    print("Non-refund rows with '-':", non_ref["order_id"].str.contains("-").sum())
    ref["parent_id"] = ref["order_id"].str.slice(0, -2)
    parent_map = non_ref.set_index("order_id")
    ref["parent_exists"] = ref["parent_id"].isin(parent_map.index)
    print("Orphan refunds (no parent):", (~ref["parent_exists"]).sum())
    print("Unique parent_ids across refunds:", ref["parent_id"].nunique(), "vs refund rows:", len(ref))
    ref_m = ref.merge(
        non_ref[["order_id", "status", "gmv_num", "disc_num", "fee_num", "created_ist", "customer_id", "store_id", "rider_id", "city_clean", "promo_code"]],
        left_on="parent_id", right_on="order_id", suffixes=("_ref", "_par"), how="left"
    )
    print("Parent status of refund rows:", ref_m["status_par"].value_counts(dropna=False).to_dict())
    print("Refund row status:", ref_m["status_ref"].value_counts(dropna=False).to_dict())
    print("Refund discount unique:", ref_m["disc_num_ref"].value_counts().head(10).to_dict())
    print("Refund delivery_fee unique:", ref_m["fee_num_ref"].value_counts().head(10).to_dict())
    print("Refund promo_code unique:", ref_m["promo_code_ref"].value_counts().to_dict())
    print("Refund delivered_minutes non-null:", ref_m["deliv_num"].notna().sum())
    gmv_diff = (ref_m["gmv_num_ref"] + ref_m["gmv_num_par"]).round(2)
    disc_diff = (ref_m["disc_num_ref"] + ref_m["disc_num_par"]).round(2)
    fee_diff = (ref_m["fee_num_ref"] + ref_m["fee_num_par"]).round(2)
    print("Refund GMV + Parent GMV == 0:", (gmv_diff == 0).sum(), "| describe:", gmv_diff.describe().to_dict())
    print("Refund GMV ratio (-ref/parent) describe:", (-ref_m["gmv_num_ref"] / ref_m["gmv_num_par"]).describe().to_dict())
    print("Refund disc == -parent disc:", (disc_diff == 0).sum(), "ref_disc == 0:", (ref_m["disc_num_ref"] == 0).sum())
    print("Refund fee == -parent fee:", (fee_diff == 0).sum(), "ref_fee == 0:", (ref_m["fee_num_ref"] == 0).sum())
    ts_lag_hr = (ref_m["created_ist_ref"] - ref_m["created_ist_par"]).dt.total_seconds() / 3600.0
    print("Refund lag (hours after parent) describe:", ts_lag_hr.describe().to_dict())
    print("Negative refund lag:", (ts_lag_hr < 0).sum())
    print("Customer mismatch (ref vs parent):", (ref_m["customer_id_ref"] != ref_m["customer_id_par"]).sum())
    print("Store mismatch (ref vs parent):", (ref_m["store_id_ref"] != ref_m["store_id_par"]).sum())
    print("Rider mismatch (ref vs parent):", (ref_m["rider_id_ref"] != ref_m["rider_id_par"]).sum())
    print("City mismatch (ref vs parent):", (ref_m["city_clean_ref"] != ref_m["city_clean_par"]).sum())
    print("\nNon-refund status counts:", non_ref["status"].value_counts().to_dict())
    print("Sample 5 refund rows vs parent:")
    print(ref_m[["order_id_ref", "status_ref", "gmv_num_ref", "disc_num_ref", "fee_num_ref", "order_id_par", "status_par", "gmv_num_par", "disc_num_par", "fee_num_par", "created_ist_par", "created_ist_ref"]].head(5).to_string())

    section("5. ORPHAN FOREIGN KEYS & CROSS-TABLE CONSISTENCY (NON-TEST, NON-REFUND)")
    print("Total non-test non-refund orders:", len(non_ref))
    print("Orphan customer_id:", (~non_ref["customer_id"].isin(customers["customer_id"])).sum())
    print("Orphan store_id:", (~non_ref["store_id"].isin(stores["store_id"])).sum())
    print("Orphan rider_id:", (~non_ref["rider_id"].isin(riders["rider_id"])).sum())
    print("Orphan exp customer_id:", (~non_ref["customer_id"].isin(exp["customer_id"])).sum())

    nr = (
        non_ref
        .merge(customers.rename(columns={"city": "cust_city"}), on="customer_id", how="left")
        .merge(stores.rename(columns={"city": "store_city"}), on="store_id", how="left")
        .merge(riders.rename(columns={"city": "rider_city"}), on="rider_id", how="left")
        .merge(exp, on="customer_id", how="left")
    )
    print("order city != customer city:", (nr["city_clean"] != nr["cust_city"]).sum())
    print("order city != store city:", (nr["city_clean"] != nr["store_city"]).sum())
    print("order city != rider city:", (nr["city_clean"] != nr["rider_city"]).sum())
    print("customer city != store city:", (nr["cust_city"] != nr["store_city"]).sum())
    if (nr["city_clean"] != nr["cust_city"]).any():
        print("  Sample order!=cust city:", nr.loc[nr["city_clean"] != nr["cust_city"], ["order_id", "city_clean", "cust_city", "store_city", "rider_city"]].head(5).to_dict("records"))

    # Signup date vs order date
    nr["signup_dt"] = pd.to_datetime(nr["signup_date"])
    nr["order_dt"] = nr["created_ist"].dt.tz_localize(None).dt.normalize()
    before_signup = nr["order_dt"] < nr["signup_dt"]
    print("Orders BEFORE customer signup_date:", before_signup.sum())

    section("6. STATUS vs DELIVERED_MINUTES & PROMISED_MINUTES")
    print(pd.crosstab(nr["status"], nr["deliv_num"].notna().rename("has_delivered_minutes")))
    print("delivered_minutes describe (DELIVERED):", nr.loc[nr["status"] == "DELIVERED", "deliv_num"].describe().to_dict())
    print("delivered_minutes <= 0:", (nr["deliv_num"] <= 0).sum())
    print("delivered_minutes > 60:", (nr["deliv_num"] > 60).sum())
    print("promised_minutes by hour_ist:")
    print(pd.crosstab(nr["hour_ist"], nr["prom_num"]))

    section("7. IMPOSSIBLE NUMERIC VALUES & OUTLIERS")
    for col in ["gmv_num", "disc_num", "fee_num"]:
        print(f"{col}: min={nr[col].min()}, p01={nr[col].quantile(0.01):.2f}, median={nr[col].median():.2f}, p99={nr[col].quantile(0.99):.2f}, max={nr[col].max()}, neg={(nr[col]<0).sum()}, zero={(nr[col]==0).sum()}")
    print("discount > gmv:", (nr["disc_num"] > nr["gmv_num"]).sum())
    print("discount > 0 with empty promo_code:", ((nr["disc_num"] > 0) & (nr["promo_code"] == "")).sum())
    print("discount == 0 with non-empty promo_code:", ((nr["disc_num"] == 0) & (nr["promo_code"] != "")).sum())
    print("GMV outliers (> 5000):", (nr["gmv_num"] > 5000).sum(), "(> 10000):", (nr["gmv_num"] > 10000).sum(), "(< 50):", (nr["gmv_num"] < 50).sum())
    if (nr["gmv_num"] > 5000).any():
        print("Top 5 GMV orders:", nr.nlargest(5, "gmv_num")[["order_id", "city_clean", "hour_ist", "gmv_num", "disc_num", "promo_code", "status"]].to_dict("records"))

    section("8. PROMO CODE AUDIT")
    print("promo_code value counts:", nr["promo_code"].value_counts().to_dict())
    for pc in ["SAVE15", "NIGHT15"]:
        sub = nr[nr["promo_code"] == pc]
        pct = (sub["disc_num"] / sub["gmv_num"] * 100).round(2)
        print(f"\nPromo {pc}: n={len(sub)}")
        print("  by hour_ist (0-5 vs 6-23):", (sub["hour_ist"] < 4).value_counts().to_dict())
        print("  hour_ist counts:", sub["hour_ist"].value_counts().sort_index().to_dict())
        print("  discount % of gmv describe:", pct.describe().to_dict())
        print("  discount amount describe:", sub["disc_num"].describe().to_dict())
        print("  min gmv:", sub["gmv_num"].min(), "max disc:", sub["disc_num"].max())
        print("  before 2026-09-28:", (sub["order_dt"] < "2026-09-28").sum(), "on/after:", (sub["order_dt"] >= "2026-09-28").sum())
        print("  by experiment_group:", sub["experiment_group"].value_counts().to_dict())
        print("  by night_enabled:", sub["night_enabled"].value_counts().to_dict())
        # Check repeated promo usage per customer
        cu = sub["customer_id"].value_counts()
        print("  uses per customer max:", cu.max(), "dist top:", cu.value_counts().sort_index().head(10).to_dict())

    section("9. NIGHT ORDERS: PRE-LAUNCH & NON-NIGHT-ENABLED STORES")
    nr["is_night"] = nr["hour_ist"].isin([0, 1, 2, 3])
    nr["post_launch"] = nr["order_dt"] >= pd.Timestamp("2026-09-28")
    print("Night (00:00-03:59 IST) x post_launch x night_enabled:")
    print(pd.crosstab([nr["is_night"].rename("night_00_04"), nr["post_launch"].rename("post_launch")], nr["night_enabled"].rename("night_enabled")))

    pre_night = nr[nr["is_night"] & ~nr["post_launch"]]
    print("\nPre-launch night orders (n={}):".format(len(pre_night)))
    print("  by date (top 15):", pre_night["order_dt"].dt.strftime("%Y-%m-%d").value_counts().sort_index().to_dict())
    print("  by hour_ist:", pre_night["hour_ist"].value_counts().sort_index().to_dict())
    print("  by source_system:", pre_night["source_system"].value_counts().to_dict())
    print("  by city_clean:", pre_night["city_clean"].value_counts().to_dict())
    print("  by store_id (top 10):", pre_night["store_id"].value_counts().head(10).to_dict())
    print("  by night_enabled:", pre_night["night_enabled"].value_counts().to_dict())
    print("  by delivery_fee:", pre_night["fee_num"].value_counts().to_dict())
    print("  by promised_minutes:", pre_night["prom_num"].value_counts().to_dict())
    print("  by status:", pre_night["status"].value_counts().to_dict())
    print("  sample created_at:", pre_night[["order_id", "created_at", "created_ist", "source_system", "store_id", "night_enabled", "delivery_fee", "promised_minutes"]].head(10).to_string())

    post_non_ne = nr[nr["is_night"] & nr["post_launch"] & (nr["night_enabled"] == "False")]
    print("\nPost-launch night orders at night_enabled=False stores (n={}):".format(len(post_non_ne)))
    print("  by date (min/max):", post_non_ne["order_dt"].min(), "to", post_non_ne["order_dt"].max())
    print("  by hour_ist:", post_non_ne["hour_ist"].value_counts().sort_index().to_dict())
    print("  by store_id:", post_non_ne["store_id"].value_counts().sort_index().to_dict())
    print("  by delivery_fee:", post_non_ne["fee_num"].value_counts().to_dict())
    print("  by source_system:", post_non_ne["source_system"].value_counts().to_dict())
    print("  by promised_minutes:", post_non_ne["prom_num"].value_counts().to_dict())
    print("  by status:", post_non_ne["status"].value_counts().to_dict())
    print("  created_ist minute distribution min/max:", post_non_ne["created_ist"].dt.minute.describe().to_dict())
    print("  sample rows:")
    print(post_non_ne[["order_id", "created_at", "created_ist", "source_system", "store_id", "city_clean", "delivery_fee", "promised_minutes"]].head(10).to_string())

    print("\nHour counts by post_launch and night_enabled (all hours 0-23):")
    print(pd.crosstab(nr["hour_ist"], [nr["post_launch"].rename("post"), nr["night_enabled"].rename("ne")]))

    section("10. DELIVERY FEE AUDIT (CONTROL ₹0 FEES, NIGHT vs DAY, PRE vs POST)")
    print(pd.crosstab([nr["post_launch"].rename("post"), nr["is_night"].rename("night"), nr["experiment_group"].rename("group")], nr["fee_num"].rename("fee")))
    ctrl_zero = nr[nr["post_launch"] & (nr["experiment_group"] == "control") & (nr["fee_num"] == 0)]
    print(f"\nPost-launch control with ₹0 fee (n={len(ctrl_zero)}):")
    print("  by is_night:", ctrl_zero["is_night"].value_counts().to_dict())
    print("  by promo_code:", ctrl_zero["promo_code"].value_counts().to_dict())
    print("  gmv describe:", ctrl_zero["gmv_num"].describe().to_dict())
    ctrl_nonzero_night = nr[nr["post_launch"] & nr["is_night"] & (nr["experiment_group"] == "control") & (nr["fee_num"] > 0)]
    print("  control night fee>0 gmv describe:", ctrl_nonzero_night["gmv_num"].describe().to_dict())
    print("  control night fee==0 by city:", ctrl_zero.loc[ctrl_zero["is_night"], "city_clean"].value_counts().to_dict())
    print("  control night fee==0 by week:", ctrl_zero.loc[ctrl_zero["is_night"], "order_dt"].dt.to_period("W").value_counts().sort_index().to_dict())
    print("  control night fee==0 by status:", ctrl_zero.loc[ctrl_zero["is_night"], "status"].value_counts().to_dict())
    print("  control night fee==0 by hour_ist:", ctrl_zero.loc[ctrl_zero["is_night"], "hour_ist"].value_counts().sort_index().to_dict())
    print("  control night fee==0 by night_enabled:", ctrl_zero.loc[ctrl_zero["is_night"], "night_enabled"].value_counts().to_dict())
    print("  control night fee==0 gmv bins vs fee==25:")
    cn = nr[nr["post_launch"] & nr["is_night"] & (nr["experiment_group"] == "control")]
    print(pd.crosstab(pd.cut(cn["gmv_num"], [0, 300, 500, 750, 1000, 1500, 2000, 100000]), cn["fee_num"]))
    # Also check treat night fee > 0 if any
    tr_night_pos = nr[nr["post_launch"] & nr["is_night"] & (nr["experiment_group"] == "free_delivery") & (nr["fee_num"] > 0)]
    print("  free_delivery night fee>0:", len(tr_night_pos))
    # Check pre-launch fee == 0
    pre_zero = nr[~nr["post_launch"] & (nr["fee_num"] == 0)]
    print("  pre-launch fee==0:", len(pre_zero), "by is_night:", pre_zero["is_night"].value_counts().to_dict())
    if len(pre_zero):
        print("    pre-launch fee==0 gmv min/median/max:", pre_zero["gmv_num"].min(), pre_zero["gmv_num"].median(), pre_zero["gmv_num"].max())
    # Check control fee==0 day
    ctrl_zero_day = ctrl_zero[~ctrl_zero["is_night"]]
    if len(ctrl_zero_day):
        print("  control DAY fee==0 gmv min/median/max:", ctrl_zero_day["gmv_num"].min(), ctrl_zero_day["gmv_num"].median(), ctrl_zero_day["gmv_num"].max())
    # Check free_delivery day fee==0
    tr_zero_day = nr[nr["post_launch"] & ~nr["is_night"] & (nr["experiment_group"] == "free_delivery") & (nr["fee_num"] == 0)]
    print("  free_delivery DAY fee==0:", len(tr_zero_day))
    if len(tr_zero_day):
        print("    free_delivery DAY fee==0 gmv min/median/max:", tr_zero_day["gmv_num"].min(), tr_zero_day["gmv_num"].median(), tr_zero_day["gmv_num"].max())
        print("    free_delivery DAY fee==0 by hour_ist:", tr_zero_day["hour_ist"].value_counts().sort_index().to_dict())
    # Check raw exact timestamp vs date for fee==0
    print("  Sample control night fee==0:")
    print(ctrl_zero.loc[ctrl_zero["is_night"], ["order_id", "customer_id", "store_id", "created_ist", "gmv_num", "disc_num", "fee_num", "promo_code", "status"]].head(10).to_string())

    section("11. DATE COVERAGE & PARTIAL WEEK")
    daily = nr.groupby(nr["order_dt"].dt.strftime("%Y-%m-%d")).agg(
        orders=("order_id", "count"),
        night_orders=("is_night", "sum"),
        min_hr=("hour_ist", "min"),
        max_hr=("hour_ist", "max"),
    )
    print("First 7 days:")
    print(daily.head(7).to_string())
    print("\nLast 10 days:")
    print(daily.tail(10).to_string())
    print("\nTotal days:", len(daily))
    print("Min date:", daily.index.min(), "Max date:", daily.index.max())
    print("Orders on 2026-11-23:", nr[nr["order_dt"] == "2026-11-23"]["hour_ist"].value_counts().sort_index().to_dict())
    print("Missing calendar dates:", pd.date_range(daily.index.min(), daily.index.max()).difference(pd.to_datetime(daily.index)).tolist())

    section("12. RIDER/STORE ACTIVITY & NIGHT ZERO-ORDER STORE-NIGHTS")
    post_ne_stores = stores.loc[stores["night_enabled"] == "True", "store_id"].tolist()
    post_dates = pd.date_range("2026-09-28", nr["order_dt"].max())
    print(f"Post-launch dates: {post_dates[0].date()} to {post_dates[-1].date()} ({len(post_dates)} dates)")
    sn = nr[nr["is_night"] & nr["post_launch"] & (nr["store_id"].isin(post_ne_stores))].groupby(["order_dt", "store_id"]).size()
    full_idx = pd.MultiIndex.from_product([post_dates, post_ne_stores], names=["order_dt", "store_id"])
    sn_full = sn.reindex(full_idx, fill_value=0)
    print(f"Total store-nights (16 * {len(post_dates)} = {len(sn_full)}): zero-order store-nights = {(sn_full == 0).sum()}")
    if (sn_full == 0).any():
        print("Zero-order store-nights:")
        print(sn_full[sn_full == 0].to_string())
    print("Orders per store-night describe:", sn_full.describe().to_dict())

if __name__ == "__main__":
    main()
