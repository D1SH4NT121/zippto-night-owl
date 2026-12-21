"""Thorough exploratory audit of all raw files for Zippto Night Owl (Phase 1)."""
from __future__ import annotations

import json
from pathlib import Path
import numpy as np
import pandas as pd

RAW = Path("data/raw")

def section(title: str) -> None:
    print("\n" + "=" * 80)
    print(title)
    print("=" * 80)

def main() -> None:
    orders = pd.read_csv(RAW / "orders.csv", dtype=str, keep_default_na=False)
    customers = pd.read_csv(RAW / "customers.csv", dtype=str, keep_default_na=False)
    exp = pd.read_csv(RAW / "experiment_assignment.csv", dtype=str, keep_default_na=False)
    stores = pd.read_csv(RAW / "stores.csv", dtype=str, keep_default_na=False)
    riders = pd.read_csv(RAW / "riders.csv", dtype=str, keep_default_na=False)
    cost_hour = pd.read_csv(RAW / "cost_rider_by_hour.csv")
    cost_sheet = json.loads((RAW / "cost_sheet.json").read_text())

    section("1. BASIC SHAPES & COLUMNS")
    for name, df in [
        ("orders", orders),
        ("customers", customers),
        ("experiment_assignment", exp),
        ("stores", stores),
        ("riders", riders),
        ("cost_rider_by_hour", cost_hour),
    ]:
        print(f"{name}: shape={df.shape}, cols={list(df.columns)}")
    print("cost_sheet:", cost_sheet)

    section("2. SAMPLE ROWS")
    for name, df in [
        ("orders", orders),
        ("customers", customers),
        ("experiment_assignment", exp),
        ("riders", riders),
    ]:
        print(f"\n--- {name} head(3) ---")
        print(df.head(3).to_string())

    section("3. BLANKS / NULL-LIKE VALUES IN EACH TABLE")
    for name, df in [
        ("orders", orders),
        ("customers", customers),
        ("experiment_assignment", exp),
        ("stores", stores),
        ("riders", riders),
    ]:
        print(f"\n--- {name} ---")
        for c in df.columns:
            s = df[c].str.strip()
            blanks = (s == "").sum()
            na_str = s.str.lower().isin(["null", "none", "nan", "na", "n/a"]).sum()
            if blanks or na_str:
                print(f"  {c}: empty={blanks}, na_like={na_str}")

    section("4. DIMENSION TABLES CHECKS")
    print("customers unique ids:", customers["customer_id"].nunique(), "rows:", len(customers))
    print("customers exact dupes:", customers.duplicated().sum())
    print("customers dup customer_id:", customers["customer_id"].duplicated().sum())
    print("customers cities:", customers["city"].value_counts().to_dict())
    print("customers signup_date range:", customers["signup_date"].min(), "to", customers["signup_date"].max())
    print("customers other categorical cols:")
    for c in customers.columns:
        if c not in ("customer_id", "signup_date") and customers[c].nunique() < 25:
            print(f"  {c}: {customers[c].value_counts().to_dict()}")

    print("\nexperiment_assignment unique customer_id:", exp["customer_id"].nunique(), "rows:", len(exp))
    print("experiment_assignment exact dupes:", exp.duplicated().sum())
    print("experiment_assignment dup customer_id:", exp["customer_id"].duplicated().sum())
    for c in exp.columns:
        if c != "customer_id" and exp[c].nunique() < 25:
            print(f"  {c}: {exp[c].value_counts().to_dict()}")
    print("exp customer_ids not in customers:", (~exp["customer_id"].isin(customers["customer_id"])).sum())
    print("customers not in exp:", (~customers["customer_id"].isin(exp["customer_id"])).sum())

    print("\nstores exact dupes:", stores.duplicated().sum(), "unique store_id:", stores["store_id"].nunique())
    print("stores cities:", stores["city"].value_counts().to_dict())
    print("stores night_enabled:", stores["night_enabled"].value_counts().to_dict())

    print("\nriders exact dupes:", riders.duplicated().sum(), "unique rider_id:", riders["rider_id"].nunique())
    print("riders cities:", riders["city"].value_counts().to_dict())
    for c in riders.columns:
        if c not in ("rider_id",) and riders[c].nunique() < 25:
            print(f"  {c}: {riders[c].value_counts().to_dict()}")

    section("5. ORDERS DUPLICATES (EXACT & BY ORDER_ID)")
    print("Total raw rows:", len(orders))
    print("Exact duplicate rows (extra):", orders.duplicated(keep="first").sum())
    o_dedup = orders.drop_duplicates(keep="first").copy()
    print("Rows after exact dedup:", len(o_dedup))
    print("Unique order_id:", o_dedup["order_id"].nunique())
    id_counts = o_dedup["order_id"].value_counts()
    print("order_id multiplicity distribution:", id_counts.value_counts().sort_index().to_dict())

    dup_ids = id_counts[id_counts > 1].index
    o_dups = o_dedup[o_dedup["order_id"].isin(dup_ids)].sort_values(["order_id", "source"] if "source" in o_dedup.columns else ["order_id"])
    print("Duplicate order_id rows:", len(o_dups), "unique ids:", len(dup_ids))
    # Detect which column differs for dup order_ids
    diff_cols = {}
    g = o_dups.groupby("order_id")
    for c in o_dedup.columns:
        if c == "order_id":
            continue
        diff_cols[c] = (g[c].nunique() > 1).sum()
    print("Columns differing across duplicate order_id rows:", diff_cols)
    print("\nSample 6 duplicate order_id pairs:")
    print(o_dups.head(12).to_string())

    if "source" in o_dedup.columns:
        print("\nSource value counts (after exact dedup):", o_dedup["source"].value_counts().to_dict())
        print("Sources per dup order_id:", o_dups.groupby("order_id")["source"].apply(lambda s: tuple(sorted(s))).value_counts().to_dict())

    section("6. ORDERS CATEGORICAL DISTRIBUTIONS (AFTER EXACT DEDUP)")
    for c in o_dedup.columns:
        nu = o_dedup[c].nunique()
        if nu <= 40:
            print(f"  {c} ({nu}): {o_dedup[c].value_counts().to_dict()}")

    section("7. TIMESTAMP FORMATS")
    ts_col = [c for c in o_dedup.columns if "time" in c.lower() or "ts" in c.lower() or "date" in c.lower()]
    print("Time-like columns in orders:", ts_col)
    for c in ts_col:
        s = o_dedup[c]
        has_z = s.str.endswith("Z")
        has_t = s.str.contains("T")
        has_plus = s.str.contains(r"\+", regex=True)
        has_slash = s.str.contains("/")
        print(f"\nColumn {c}: len_counts={s.str.len().value_counts().to_dict()}")
        print(f"  endsWith Z={has_z.sum()}, contains T={has_t.sum()}, contains +={has_plus.sum()}, contains /={has_slash.sum()}")
        if "source" in o_dedup.columns:
            print("  by source:")
            print(pd.crosstab(o_dedup["source"], has_z.rename("ends_Z")))
            for src in o_dedup["source"].unique():
                sub = o_dedup.loc[o_dedup["source"] == src, c]
                print(f"    source={src} samples:", sub.head(5).tolist())
                print(f"    source={src} len_counts:", sub.str.len().value_counts().to_dict())

    section("8. CHECK CROSS-SOURCE TIMESTAMP MATCHING")
    def parse_to_ist(df: pd.DataFrame, col: str = "order_ts") -> pd.Series:
        s = df[col].str.strip()
        is_utc = s.str.endswith("Z") | s.str.contains(r"\+00:00", regex=True)
        out = pd.Series(pd.NaT, index=df.index, dtype="datetime64[ns, Asia/Kolkata]")
        if is_utc.any():
            utc_vals = pd.to_datetime(s[is_utc], utc=True, errors="coerce", format="mixed")
            out.loc[is_utc] = utc_vals.dt.tz_convert("Asia/Kolkata")
        if (~is_utc).any():
            ist_vals = pd.to_datetime(s[~is_utc], errors="coerce", format="mixed")
            out.loc[~is_utc] = ist_vals.dt.tz_localize("Asia/Kolkata")
        return out

    # Find timestamp column
    order_ts_col = "order_ts" if "order_ts" in o_dedup.columns else ts_col[0]
    o_dedup["ts_ist"] = parse_to_ist(o_dedup, order_ts_col)
    print(f"Unparseable {order_ts_col}:", o_dedup["ts_ist"].isna().sum())
    print("ts_ist min:", o_dedup["ts_ist"].min(), "max:", o_dedup["ts_ist"].max())

    # Compare timestamps of duplicate pairs
    if "source" in o_dedup.columns:
        o_dups2 = o_dedup[o_dedup["order_id"].isin(dup_ids)].copy()
        piv = o_dups2.pivot_table(index="order_id", columns="source", values="ts_ist", aggfunc="first")
        if piv.shape[1] == 2:
            c0, c1 = piv.columns[0], piv.columns[1]
            diff_sec = (piv[c0] - piv[c1]).dt.total_seconds()
            print(f"Timestamp diff ({c0} - {c1}) seconds describe:")
            print(diff_sec.describe().to_string())
            print("diff_sec == 0:", (diff_sec == 0).sum(), "| abs(diff_sec) <= 60:", (diff_sec.abs() <= 60).sum(), "| abs(diff_sec) > 60:", (diff_sec.abs() > 60).sum())
            if (diff_sec.abs() > 0).any():
                print("Value counts of top 10 diff_sec:", diff_sec.value_counts().head(10).to_dict())

    section("9. TEST ROWS & REFUNDS")
    print("is_test counts:", o_dedup["is_test"].value_counts().to_dict() if "is_test" in o_dedup.columns else "NO is_test col")
    starts_t = o_dedup["order_id"].str.startswith("T")
    c_test = o_dedup["customer_id"].str.contains("TEST|QA", case=False, na=False)
    print("order_id starts with T:", starts_t.sum())
    print("customer_id contains TEST|QA:", c_test.sum())
    if "is_test" in o_dedup.columns:
        is_t_flag = o_dedup["is_test"].str.lower().isin(["true", "1", "yes"])
        print("Cross-tab is_test vs starts_T vs C_TEST_QA:")
        print(pd.crosstab([is_t_flag.rename("flag"), starts_t.rename("starts_T")], c_test.rename("cust_test")))
        print("Unique order_id for test rows:", o_dedup.loc[is_t_flag | starts_t | c_test, "order_id"].nunique())
        print("Sample test customers:", o_dedup.loc[is_t_flag | starts_t | c_test, "customer_id"].value_counts().head(10).to_dict())
        print("Sample non-T order_id with is_test=True:", o_dedup.loc[is_t_flag & ~starts_t, "order_id"].head(5).tolist())
        print("Sample T order_id with is_test=False:", o_dedup.loc[~is_t_flag & starts_t, "order_id"].head(5).tolist())
        print("Test rows present in customers.csv?:", o_dedup.loc[is_t_flag | starts_t | c_test, "customer_id"].isin(customers["customer_id"]).sum())

    is_ref = o_dedup["order_id"].str.endswith("-R")
    print("\norder_id ends with -R:", is_ref.sum())
    if "gmv_inr" in o_dedup.columns:
        gmv_col = "gmv_inr"
    else:
        gmv_col = [c for c in o_dedup.columns if "gmv" in c.lower()][0]
    gmv_num = pd.to_numeric(o_dedup[gmv_col], errors="coerce")
    print(f"Negative {gmv_col}:", (gmv_num < 0).sum(), "| Zero:", (gmv_num == 0).sum())
    print(f"Cross-tab ends_R vs neg_gmv:")
    print(pd.crosstab(is_ref.rename("ends_R"), (gmv_num < 0).rename("neg_gmv")))
    print("Other order_ids with '-' in them:", o_dedup["order_id"].str.contains("-") .sum(), "non-R with '-':", (o_dedup["order_id"].str.contains("-") & ~is_ref).sum())
    if (o_dedup["order_id"].str.contains("-") & ~is_ref).any():
        print("Sample non-R with '-':", o_dedup.loc[o_dedup["order_id"].str.contains("-") & ~is_ref, "order_id"].head(10).tolist())

if __name__ == "__main__":
    main()
