"""Check refund details, duplicate sub-types, and unlisted anomalies."""
from pathlib import Path
import pandas as pd

RAW = Path("data/raw")
orders_raw = pd.read_csv(RAW / "orders.csv", dtype=str, keep_default_na=False)
stores = pd.read_csv(RAW / "stores.csv", dtype=str, keep_default_na=False)
exp = pd.read_csv(RAW / "experiment_assignment.csv", dtype=str, keep_default_na=False)
customers = pd.read_csv(RAW / "customers.csv", dtype=str, keep_default_na=False)

o = orders_raw.drop_duplicates(keep="first").copy()
# Check duplicate sub-types before cross-source dedup
vc = o["order_id"].value_counts()
dup_ids = vc[vc > 1].index
od = o[o["order_id"].isin(dup_ids)]
src_pat = od.groupby("order_id")["source_system"].apply(lambda x: tuple(sorted(x)))
for pat in [("app", "app"), ("legacy_pos", "legacy_pos"), ("app", "legacy_pos")]:
    ids = src_pat[src_pat == pat].index
    sub = od[od["order_id"].isin(ids)]
    diffs = {c: int((sub.groupby("order_id")[c].nunique() > 1).sum()) for c in orders_raw.columns if c != "order_id"}
    print(f"Dup pattern {pat}: {len(ids)} pairs | differing cols: { {k:v for k,v in diffs.items() if v} }")
print("Raw order_id multiplicity:", orders_raw["order_id"].value_counts().value_counts().sort_index().to_dict())

# Parse IST
s = o["created_at"].str.strip()
is_utc = s.str.endswith("Z")
ist = pd.Series(pd.NaT, index=o.index, dtype="datetime64[ns, Asia/Kolkata]")
ist.loc[is_utc] = pd.to_datetime(s[is_utc], utc=True, format="mixed").dt.tz_convert("Asia/Kolkata")
ist.loc[~is_utc] = pd.to_datetime(s[~is_utc], format="mixed").dt.tz_localize("Asia/Kolkata")
o["created_ist"] = ist
o["ist_date"] = o["created_ist"].dt.strftime("%Y-%m-%d")
o["ist_hour"] = o["created_ist"].dt.hour
o["gmv_num"] = pd.to_numeric(o["gmv"])
o["disc_num"] = pd.to_numeric(o["discount"])
o["fee_num"] = pd.to_numeric(o["delivery_fee"])
o["deliv_num"] = pd.to_numeric(o["delivered_minutes"], errors="coerce")
o["prom_num"] = pd.to_numeric(o["promised_minutes"])

o = o.sort_values(["order_id", "source_system"]).drop_duplicates(subset=["order_id"], keep="first")
nt = o[o["is_test"] != "True"].copy()
refs = nt[nt["order_id"].str.endswith("-R")].copy()
nr = nt[~nt["order_id"].str.endswith("-R")].copy()

print("\n=== REFUND vs PARENT DETAILS ===")
refs["parent_id"] = refs["order_id"].str.slice(0, -2)
rm = refs[["order_id", "parent_id", "created_ist", "ist_date", "ist_hour", "gmv_num", "source_system"]].merge(
    nr[["order_id", "created_ist", "ist_date", "ist_hour", "gmv_num", "disc_num", "fee_num", "promo_code", "status", "source_system", "city", "store_id", "customer_id"]],
    left_on="parent_id", right_on="order_id", suffixes=("_ref", "_par"), how="left"
)
rm["lag_hr"] = (rm["created_ist_ref"] - rm["created_ist_par"]).dt.total_seconds() / 3600
rm["ref_ratio"] = -rm["gmv_num_ref"] / rm["gmv_num_par"]
print("lag_hr quantiles:", rm["lag_hr"].quantile([0, 0.25, 0.5, 0.75, 0.99, 1.0]).round(3).to_dict())
print("ref_ratio quantiles:", rm["ref_ratio"].quantile([0, 0.1, 0.25, 0.5, 0.75, 0.9, 1.0]).round(4).to_dict())
print("ref_ratio == 1.0 (full refund):", (rm["ref_ratio"] == 1.0).sum(), "| >= 0.999:", (rm["ref_ratio"] >= 0.999).sum())
print("same IST date:", (rm["ist_date_ref"] == rm["ist_date_par"]).sum(), "/", len(rm))
print("parent 2026-11-22 -> ref 2026-11-23:", ((rm["ist_date_par"] == "2026-11-22") & (rm["ist_date_ref"] == "2026-11-23")).sum())
print("ref source != parent source:", (rm["source_system_ref"] != rm["source_system_par"]).sum())
print("Sample ref vs parent:")
print(rm[["order_id_ref", "ist_date_par", "ist_hour_par", "ist_date_ref", "ist_hour_ref", "gmv_num_par", "gmv_num_ref", "disc_num", "fee_num"]].head(8).to_string())

print("\n=== CHECK REFUND & CANCEL RATES BY DAY/NIGHT & GROUP ===")
nr = nr.merge(exp[["customer_id", "experiment_group"]], on="customer_id", how="left")
nr = nr.merge(refs[["parent_id", "gmv_num"]].rename(columns={"parent_id": "order_id", "gmv_num": "refund_gmv"}), on="order_id", how="left")
nr["refund_gmv"] = nr["refund_gmv"].fillna(0.0)
nr["is_refunded"] = nr["refund_gmv"] < 0
nr["is_night"] = nr["ist_hour"].isin([0, 1, 2, 3])
nr["post"] = nr["ist_date"] >= "2026-09-28"
print(nr.groupby(["post", "is_night", "experiment_group"]).agg(
    orders=("order_id", "count"),
    cancel_pct=("status", lambda s: round((s == "CANCELLED").mean() * 100, 2)),
    refund_pct=("is_refunded", lambda s: round(s.mean() * 100, 2)),
    refund_of_deliv_pct=("is_refunded", lambda s: round(s.sum() / (nr.loc[s.index, "status"] == "DELIVERED").sum() * 100, 2)),
    avg_gmv=("gmv_num", lambda s: round(s.mean(), 2)),
    avg_disc=("disc_num", lambda s: round(s.mean(), 2)),
    avg_fee=("fee_num", lambda s: round(s.mean(), 2)),
    on_time_pct=("deliv_num", lambda s: round((s.dropna() <= nr.loc[s.dropna().index, "prom_num"]).mean() * 100, 2)),
).to_string())

print("\n=== CHECK UNLISTED ANOMALIES ===")
# Duplicate (customer_id, created_ist) exact same timestamp?
print("Dup (customer_id, created_ist) pairs:", nr.duplicated(subset=["customer_id", "created_ist"]).sum())
# Hours present
print("Missing hours of day (0-23):", sorted(set(range(24)) - set(nr["ist_hour"].unique())))
# Customers with zero orders
active_custs = set(nr["customer_id"].unique())
print("Assigned customers with 0 orders overall:", len(customers) - len(active_custs))
active_post = set(nr.loc[nr["post"], "customer_id"].unique())
print("Assigned customers with 0 orders in POST period:", len(customers) - len(active_post))
active_post_night = set(nr.loc[nr["post"] & nr["is_night"], "customer_id"].unique())
print("Assigned customers with 0 NIGHT orders in POST period:", len(customers) - len(active_post_night))
# Promo cap check: 15% capped at 75?
for pc in ["SAVE15", "NIGHT15"]:
    sub = nr[nr["promo_code"] == pc]
    expected = (sub["gmv_num"] * 0.15).clip(upper=75.0).round(2)
    diff = (sub["disc_num"] - expected).abs()
    print(f"Promo {pc}: exact match min(15%*gmv, 75)? max_abs_diff={diff.max():.4f}, mismatches(>0.02)={(diff>0.02).sum()}")
# Refunded orders in source==DELIVERED: what share of delivered GMV refunded?
print("Total parent GMV:", f"{nr['gmv_num'].sum():,.2f}", "| Total refund GMV:", f"{nr['refund_gmv'].sum():,.2f}", "| Net GMV:", f"{(nr['gmv_num'] + nr['refund_gmv']).sum():,.2f}")
print("Delivered orders GMV:", f"{nr.loc[nr['status']=='DELIVERED', 'gmv_num'].sum():,.2f}")
print("Cancelled orders GMV:", f"{nr.loc[nr['status']=='CANCELLED', 'gmv_num'].sum():,.2f}")
print("Check if ANY CANCELLED order has promo_code or fee==0 in control:")
print("  CANCELLED promo_code:", nr.loc[nr["status"]=="CANCELLED", "promo_code"].value_counts().to_dict())
print("  Total GMV of non-refunded rows vs exact refund_gmv check: disc on cancelled:", f"{nr.loc[nr['status']=='CANCELLED', 'disc_num'].sum():,.2f}", "fee on cancelled:", f"{nr.loc[nr['status']=='CANCELLED', 'fee_num'].sum():,.2f}")
# Check if any rider has 0 orders
riders = pd.read_csv(RAW / "riders.csv", dtype=str, keep_default_na=False)
print("Riders with 0 orders:", (~riders["rider_id"].isin(nr["rider_id"])).sum())
print("Orders per rider min/median/max:", nr["rider_id"].value_counts().agg(["min", "median", "max"]).to_dict())
# Check if any legacy_pos night orders exist post-launch (confirming night uses both sources)
print("Post-launch night by source_system:", nr.loc[nr["post"] & nr["is_night"], "source_system"].value_counts().to_dict())
# Check if any order has negative discount or >75 discount
print("Any discount > 75:", (nr["disc_num"] > 75).sum())
# Check raw non-test refund rows that were duplicate
print("Note on raw total rows GMV: check sum(orders_raw.gmv) before dedup vs after:")
raw_gmv = pd.to_numeric(orders_raw["gmv"]).sum()
print(f"  raw={raw_gmv:,.2f}")
print("  Check if GMV exact rounding to 2 decimals:", (nr["gmv_num"].round(2) != nr["gmv_num"]).sum())
