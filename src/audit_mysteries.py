"""Verify why raw observations differed from post-IST, post-refund-separation results."""
from pathlib import Path
import pandas as pd

RAW = Path("data/raw")
orders_raw = pd.read_csv(RAW / "orders.csv", dtype=str, keep_default_na=False)
stores = pd.read_csv(RAW / "stores.csv", dtype=str, keep_default_na=False)
exp = pd.read_csv(RAW / "experiment_assignment.csv", dtype=str, keep_default_na=False)

o = orders_raw.drop_duplicates(keep="first").copy()
o["is_test_bool"] = o["is_test"].eq("True")
o["is_refund"] = o["order_id"].str.endswith("-R")
o["fee_num"] = pd.to_numeric(o["delivery_fee"])
o["raw_hour"] = pd.to_numeric(o["created_at"].str.slice(11, 13))
o["raw_date"] = o["created_at"].str.slice(0, 10)

# Parse IST
s = o["created_at"].str.strip()
is_utc = s.str.endswith("Z")
ist = pd.Series(pd.NaT, index=o.index, dtype="datetime64[ns, Asia/Kolkata]")
ist.loc[is_utc] = pd.to_datetime(s[is_utc], utc=True, format="mixed").dt.tz_convert("Asia/Kolkata")
ist.loc[~is_utc] = pd.to_datetime(s[~is_utc], format="mixed").dt.tz_localize("Asia/Kolkata")
o["created_ist"] = ist
o["ist_date"] = o["created_ist"].dt.strftime("%Y-%m-%d")
o["ist_hour"] = o["created_ist"].dt.hour

o = o.sort_values(["order_id", "source_system"]).drop_duplicates(subset=["order_id"], keep="first")
o = o.merge(stores[["store_id", "night_enabled"]], on="store_id", how="left")
o = o.merge(exp[["customer_id", "experiment_group"]], on="customer_id", how="left")

nt = o[~o["is_test_bool"]].copy()
nr = nt[~nt["is_refund"]].copy()

print("=== A. RAW HOURS 0-3 BEFORE UTC->IST CONVERSION (non-test, non-refund) ===")
raw_night = nr[nr["raw_hour"].isin([0, 1, 2, 3])]
print("Raw 00-04 count:", len(raw_night))
print("By source_system:", raw_night["source_system"].value_counts().to_dict())
print("By (source_system, raw_date < 2026-09-28):")
print(pd.crosstab(raw_night["source_system"], (raw_night["raw_date"] < "2026-09-28").rename("pre_launch_raw")))
print("By (source_system, night_enabled):")
print(pd.crosstab(raw_night["source_system"], raw_night["night_enabled"]))
print("What IST hours are legacy_pos raw 00-04 actually in?")
print(raw_night.loc[raw_night["source_system"] == "legacy_pos", "ist_hour"].value_counts().sort_index().to_dict())

print("\n=== B. CHECK REFUND TIMESTAMPS & 2026-11-23 ===")
refs = nt[nt["is_refund"]].copy()
print("Non-refund IST date max:", nr["ist_date"].max(), "| Refund IST date max:", refs["ist_date"].max())
print("Refund rows on 2026-11-23:", (refs["ist_date"] == "2026-11-23").sum())
print("Refund rows on 2026-11-23 IST hours:", refs.loc[refs["ist_date"] == "2026-11-23", "ist_hour"].value_counts().sort_index().to_dict())
print("Non-refund raw_date == 2026-11-23:", (nr["raw_date"] == "2026-11-23").sum())
print("Refund raw_date == 2026-11-23:", (refs["raw_date"] == "2026-11-23").sum())
print("Test rows IST date max:", o.loc[o["is_test_bool"], "ist_date"].max())
print("Check if ANY non-test row (incl refunds) has IST date == 2026-11-23:", (nt["ist_date"] == "2026-11-23").sum())
print("  min/max IST ts on 2026-11-23:", nt.loc[nt["ist_date"] == "2026-11-23", "created_ist"].min(), nt.loc[nt["ist_date"] == "2026-11-23", "created_ist"].max())

print("\n=== C. CHECK ₹0 DELIVERY FEES IN CONTROL (INCL REFUNDS & TEST) ===")
print("Control ₹0 fee in non-test INCLUDING refunds:")
print(pd.crosstab([nt["is_refund"].rename("is_refund"), (nt["ist_date"] >= "2026-09-28").rename("post"), nt["experiment_group"]], nt["fee_num"]))
print("Also test rows fee counts:", o.loc[o["is_test_bool"], "fee_num"].value_counts().to_dict())
print("Refund rows in night (00-04 IST) post-launch by group:", pd.crosstab(refs["experiment_group"], refs["ist_hour"].isin([0,1,2,3]).rename("ref_night_hr")))

print("\n=== D. CHECK REFUND VS PARENT ORDER DETAILS (HOUR, DATE, EXACT GMV) ===")
parents = nr[["order_id", "created_ist", "ist_date", "ist_hour", "gmv", "discount", "delivery_fee", "promo_code", "status"]].copy()
parents["gmv"] = pd.to_numeric(parents["gmv"])
parents["discount"] = pd.to_numeric(parents["discount"])
parents["delivery_fee"] = pd.to_numeric(parents["delivery_fee"])
refs["parent_id"] = refs["order_id"].str.slice(0, -2)
refs["gmv_ref"] = pd.to_numeric(refs["gmv"])
rm = refs.merge(parents, left_on="parent_id", right_on="order_id", suffixes=("_ref", "_par"), how="left")
print("Sample 10 refund vs parent pairs:")
print(rm[["order_id_ref", "created_ist_par", "created_ist_ref", "gmv_par", "gmv_ref", "discount", "delivery_fee_par"]].head(10).to_string())
rm["lag_hr"] = (rm["created_ist_ref"] - rm["created_ist_par"]).dt.total_seconds() / 3600
print("Refund lag (hr) quantiles:", rm["lag_hr"].quantile([0, 0.25, 0.5, 0.75, 0.99, 1.0]).to_dict())
print("Refund ratio (-gmv_ref / gmv_par) quantiles:", (-rm["gmv_ref"] / rm["gmv_par"]).quantile([0, 0.1, 0.25, 0.5, 0.75, 0.9, 1.0]).to_dict())
print("Refund same IST date as parent:", (rm["ist_date_ref"] == rm["ist_date_par"]).sum(), "/", len(rm))
print("Refund parent on 2026-11-22, refund on 2026-11-23:", ((rm["ist_date_par"] == "2026-11-22") & (rm["ist_date_ref"] == "2026-11-23")).sum())
print("Refund parent at night (00-04 IST), refund at day:", (rm["ist_hour_par"].isin([0,1,2,3]) & ~rm["ist_hour_ref"].isin([0,1,2,3])).sum())
print("Refund parent at day, refund at night (00-04 IST):", (~rm["ist_hour_par"].isin([0,1,2,3]) & rm["ist_hour_ref"].isin([0,1,2,3])).sum())

print("\n=== E. CHECK EXACT DUPLICATE + CROSS-SOURCE DUPLICATE DETAILS ===")
dup_raw_mask = orders_raw.duplicated(keep="first")
print("Exact duplicates by source_system:", orders_raw.loc[dup_raw_mask, "source_system"].value_counts().to_dict())
print("Are ANY cross-source dup rows also exact duplicates? Check order_ids appearing >=3 times in RAW:", (orders_raw["order_id"].value_counts() >= 3).sum())
vc_raw = orders_raw["order_id"].value_counts()
print("RAW order_id multiplicity:", vc_raw.value_counts().sort_index().to_dict())
# Check if cross-source dup prefers app vs legacy_pos matters
o_dedup = orders_raw.drop_duplicates(keep="first")
vc_d = o_dedup["order_id"].value_counts()
dup_ids = vc_d[vc_d > 1].index
od = o_dedup[o_dedup["order_id"].isin(dup_ids)]
print("Dup pairs with source==('app','app'): sample 3:")
aa_ids = od.groupby("order_id")["source_system"].apply(lambda x: tuple(sorted(x)) == ("app", "app"))
aa_sample = aa_ids[aa_ids].index[:3]
print(od[od["order_id"].isin(aa_sample)].sort_values("order_id")[["order_id", "city", "created_at", "source_system", "gmv"]].to_string())
print("Dup pairs with source==('legacy_pos','legacy_pos'): sample 3:")
ll_ids = od.groupby("order_id")["source_system"].apply(lambda x: tuple(sorted(x)) == ("legacy_pos", "legacy_pos"))
ll_sample = ll_ids[ll_ids].index[:3]
print(od[od["order_id"].isin(ll_sample)].sort_values("order_id")[["order_id", "city", "created_at", "source_system", "gmv"]].to_string())
print("In ('app','app') dup pairs, which cols differ?")
oda = od[od["order_id"].isin(aa_ids[aa_ids].index)]
print({c: int((oda.groupby("order_id")[c].nunique() > 1).sum()) for c in orders_raw.columns if c != "order_id"})
print("In ('legacy_pos','legacy_pos') dup pairs, which cols differ?")
odl = od[od["order_id"].isin(ll_ids[ll_ids].index)]
print({c: int((odl.groupby("order_id")[c].nunique() > 1).sum()) for c in orders_raw.columns if c != "order_id"})
