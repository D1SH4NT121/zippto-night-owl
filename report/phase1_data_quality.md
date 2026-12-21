# Phase 1: Data Quality & Cleaning Summary

- **Raw file rows**: 340,249 (GMV sum: ₹183,089,049.26)
- **Clean real orders**: 325,642 (Gross GMV: ₹184,475,817.77; Refund GMV: ₹-3,374,553.45; Net GMV: ₹181,101,264.32)
- **Refunds separated & linked**: 10,005 (all 1:1 to DELIVERED parents, exact +6.0h lag, mean refund ratio 60.0%)
- **Test rows quarantined**: 900
- **Date coverage (real orders)**: 2026-08-03 to 2026-11-22 (112 full days = 16 full weeks)

## Cleaning Audit Table

| Step | Issue | Rows Affected | Fix | Reason | Rows Before | Rows After | GMV Before (₹) | GMV After (₹) | GMV Delta (₹) |
|---:|---|---:|---|---|---:|---:|---:|---:|---:|
| 1 | Exact duplicate rows | 1,133 | Drop identical duplicate rows, keeping first occurrence. | Exact copies inflate order counts, GMV, and revenue without representing new events. | 340,249 | 339,116 | 183,089,049.26 | 182,488,139.20 | -600,910.06 |
| 2 | Inconsistent city spellings (13 -> 4) | 102,281 | Map all casing, whitespace, and alias variants (BLR, Bangalore, Bombay, Gurgaon, Hyd) to canonical names. | Prevents splitting city metrics and ensures cross-source duplicate matching agrees on city. | 339,116 | 339,116 | 182,488,139.20 | 182,488,139.20 | +0.00 |
| 3 | Mixed timezones & timestamp formats (UTC vs IST) | 102,044 | Parse legacy_pos '...Z' timestamps as UTC and convert to IST (+05:30); localize naive app timestamps as IST. | UTC timestamps appear 5h30m earlier, falsely placing 06:00-09:29 IST morning orders into 00:00-03:59 night hours. | 339,116 | 339,116 | 182,488,139.20 | 182,488,139.20 | +0.00 |
| 4 | Duplicate order_ids after exact dedup (cross-source & spelling variants) | 2,569 | Verify exact match on all business fields + IST timestamp + clean city; keep one row per order_id (prefer 'app' over 'legacy_pos'). | Same orders logged twice (1,547 app+legacy_pos, 892 app+app city-variant, 130 legacy_pos+legacy_pos city-variant) double-count volume and GMV. | 339,116 | 336,547 | 182,488,139.20 | 181,102,164.32 | -1,385,974.88 |
| 5 | QA / test orders (is_test=True, T-prefix, C_TEST_QA) | 900 | Exclude test rows and quarantine them to test_rows_quarantine.parquet. | Synthetic QA traffic (900 unique orders, Rs 1 each) is not real customer demand. | 336,547 | 335,647 | 181,102,164.32 | 181,101,264.32 | -900.00 |
| 6 | Separate refund rows (<order_id>-R, negative GMV) | 10,005 | Move -R rows to refunds_clean.parquet and net refund_gmv onto each DELIVERED parent (net_gmv = gmv + refund_gmv). | Refunds are adjustments to delivered orders, not separate orders; keeping them as rows distorts order counts, fee rules (all carry Rs 0 fee), and creates a 36-row spill into 2026-11-23. | 335,647 | 325,642 | 181,101,264.32 | 181,101,264.32 | +0.00 |
| 7 | Integrity & enrichment checks (FKs, city match, dates, promos, fees) | 0 | Join dimension tables & derive IST calendar columns; verify 0 orphan keys, 0 city mismatches, 0 promo breaches, 0 control Rs 0 real fees. | Confirms no hidden data corruption remains before unit economics and experiment analysis. | 325,642 | 325,642 | 181,101,264.32 | 181,101,264.32 | +0.00 |
