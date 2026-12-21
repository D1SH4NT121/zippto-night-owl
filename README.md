# Zippto Night Owl — Late-Night Delivery & Free-Delivery Case Study

End-to-end data analytics case study evaluating Zippto's late-night delivery launch (`00:00–04:00 IST`) and night free-delivery experiment (`₹0` vs `₹25`). Every figure is computed reproducibly from repository code (`seed = 42`), verified with DuckDB SQL and automated tests, and surfaced identically in both a 7-page PDF report and a 6-page Streamlit dashboard.

- **Live dashboard:** `[LIVE_DASHBOARD_URL — add Streamlit Community Cloud link after deploying]`
- **PDF report & 1-page CFO memo:** [report/report.pdf](report/report.pdf)
- **Dataset (`v1.1`):** https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797833337810-zippto_night_owl_v1.1.zip
- **Official business questions:** [questions.md](questions.md)
- **Minor development & AI assistance log:** [AI_LOG.md](AI_LOG.md)

---

## Table of Contents

1. [Project Overview](#1-project-overview)
2. [Business Problem & Objectives](#2-business-problem--objectives)
3. [Dataset Description](#3-dataset-description)
4. [Technology Stack](#4-technology-stack)
5. [Architecture & Workflow](#5-architecture--workflow)
6. [Data Cleaning & Quality Assurance](#6-data-cleaning--quality-assurance)
7. [Business Definitions & Unit Economics](#7-business-definitions--unit-economics)
8. [SQL Analysis — The 12 Business Questions](#8-sql-analysis--the-12-business-questions)
9. [Experimentation & Statistical Methodology](#9-experimentation--statistical-methodology)
10. [Key Business Findings](#10-key-business-findings)
11. [Recommendations & Business Impact](#11-recommendations--business-impact)
12. [Streamlit Dashboard Features](#12-streamlit-dashboard-features)
13. [PDF Report & Executive CFO Memo](#13-pdf-report--executive-cfo-memo)
14. [Project Structure](#14-project-structure)
15. [Installation & How to Run](#15-installation--how-to-run)
16. [Testing & Validation](#16-testing--validation)
17. [Limitations, Assumptions & Statistical Cautions](#17-limitations-assumptions--statistical-cautions)
18. [Future Improvements](#18-future-improvements)
19. [AI Assistance & Project Ownership](#19-ai-assistance--project-ownership)

---

## 1. Project Overview

Zippto launched late-night grocery delivery (`00:00–04:00 IST`) across 16 of its 28 stores on **28 September 2026** and simultaneously ran a randomised fee-waiver test charging half of assigned customers `₹0` delivery at night and the other half `₹25` (daytime delivery remained `₹15` for both groups).

This project covers **16 full IST weeks** (**3 August – 22 November 2026**): 8 pre-launch weeks (`W1–W8`) and 8 post-launch weeks (`W9–W16`). It answers two **separate** decisions:

1. **Night delivery decision:** Are late-night orders making or losing money, and should Zippto keep `00:00–04:00 IST` operations?
2. **Fee waiver decision:** Should Zippto keep free delivery at night (`₹0`) or charge `₹25`?

### Headline Snapshot

| Metric | Value | Source |
| --- | --- | --- |
| Clean delivered orders (16 weeks) | **316,981** (of 325,642 real orders) | `data/processed/phase2_summary.json` |
| Canonical Gross / Net GMV (excl. cancelled) | **₹17,96,31,206.20** / **₹17,62,56,652.75** | `data/processed/phase2_summary.json` |
| Night margin per order (before / after fixed store cost) | **+₹45.87** / **−₹24.36** (−₹7,14,893.05 total) | `data/processed/phase2_by_day_night.csv` |
| Free-delivery night margin impact (CUPED, all assigned users) | **−₹12.73 / customer** (−₹2,68,557.58 treated arm) | `data/processed/phase4_summary.json` |
| Free-delivery weekly night order lift | **+36.6%** (W1) → **−0.03%** (W8) | `data/processed/phase4_novelty_weekly.csv` |
| Cities breaking even at ₹25 (Weeks 5–8 steady state) | **1 of 4** (Bengaluru only) | `data/processed/phase2_city_breakeven_control_scaled.csv` |

---

## 2. Business Problem & Objectives

- **CFO concern:** Late-night delivery adds fixed store-operating cost (`₹2,300` per night-enabled store per night) and higher rider pay (`₹58`/order), potentially burning cash.
- **Growth hypothesis:** Late-night delivery and free delivery build habit and drive incremental demand.

**Objectives:**
- Audit and clean raw multi-source order data with reproducible assertion tests.
- Build unit economics and sensitivity analyses across hour bands, cities, and fee scenarios.
- Answer all 12 official business questions using live DuckDB SQL queries.
- Evaluate the fee-waiver experiment cleanly at the **customer** level (the unit of randomisation) and separately evaluate the non-randomised night rollout using Difference-in-Differences (DiD).
- Stress-test the final recommendation (city sensitivity, hub consolidation, exact break-even fees).
- Deliver a synced interactive Streamlit dashboard and a 7-page PDF report with a 1-page CFO memo.

---

## 3. Dataset Description

Downloaded from CloudFront (`v1.1`, `zippto_night_owl_v1.1.zip`). SHA-256 checksums were verified byte-for-byte identical across all 7 data files in the earlier GitHub `v1` release, the CloudFront `v1` link, and the CloudFront `v1.1` link (`v1.1` adds `questions.md`).

| File | Raw Rows | Columns | Purpose |
| --- | ---: | --- | --- |
| `orders.csv` | 340,249 | `order_id`, `customer_id`, `store_id`, `rider_id`, `city`, `created_at`, `source_system`, `status`, `gmv`, `discount`, `delivery_fee`, `promo_code`, `promised_minutes`, `delivered_minutes`, `is_test` | Order, refund (`-R`), duplicate, and test rows |
| `customers.csv` | 42,000 | `customer_id`, `city`, `signup_date` | Customer master table |
| `experiment_assignment.csv` | 42,000 | `customer_id`, `experiment_group`, `assigned_at` | Fee-waiver group (`control` vs `free_delivery`) |
| `stores.csv` | 28 | `store_id`, `city`, `night_enabled` | 16 night-enabled (4/city), 12 day-only (3/city) |
| `riders.csv` | 240 | `rider_id`, `city` | Rider master table |
| `cost_sheet.json` | — | `gross_margin_on_goods` (`0.22`), `packaging_cost_per_order` (`7.0`), `night_store_cost_per_store_per_night_inr` (`2300.0`) | Unit economics parameters |
| `cost_rider_by_hour.csv` | 24 | `hour`, `rider_cost_per_order` | `₹58` (`00–03`), `₹42` (`04–05`, `22–23`), `₹34` (`06–21`) |

*(Hours `04:00–06:00 IST` are closed and contain zero real orders.)*

---

## 4. Technology Stack

Requirements are pinned in [requirements.txt](requirements.txt):

| Layer | Libraries | Role |
| --- | --- | --- |
| Data processing | `pandas>=2.2`, `numpy>=1.26`, `pyarrow>=15.0` | Cleaning pipeline, Parquet cubes, aggregations |
| SQL & analytics | `duckdb>=1.0` | Live SQL execution (`q01–q12`, Phase 2 & 4 checks) |
| Statistics | `scipy>=1.11`, `statsmodels>=0.14`, `scikit-learn>=1.4` | Chi-square, Welch t-tests, CUPED, OLS/TWFE, bootstrap |
| Dashboard | `streamlit>=1.35`, `plotly>=5.20` | 6-page interactive Bento dashboard & charts |
| Reporting | `reportlab>=4.0`, `matplotlib>=3.8`, `seaborn>=0.13` | Publication charts & 7-page PDF (`DejaVuSans` TTF for `₹`) |
| Testing | Automated assertion scripts in `tests/` (plus `pytest>=8.0` listed in `requirements.txt`) | 28 end-to-end checks incl. `AppTest` |

---

## 5. Architecture & Workflow

```text
data/raw/ (7 files, v1.1)
   │
   ▼  src/clean.py (seed = 42)
data/processed/orders_clean.parquet, refunds_clean.parquet,
               test_rows_quarantine.parquet, phase1_cleaning_log.csv
   │
   ├──► src/metrics.py + sql/phase2_unit_economics.sql
   │        └──► orders_with_economics.parquet, phase2_*.csv/json
   │
   ├──► src/run_questions.py + sql/q01..q12.sql (DuckDB)
   │        └──► phase3_answers.csv/json, report/phase3_questions.md
   │
   ├──► src/experiment.py + sql/phase4_experiment.sql
   │        └──► phase4_*.csv/json, report/phase4_experiment.md
   │
   ├──► src/challenge_check.py
   │        └──► phase6_city_sensitivity_rs25.csv, phase6_hub_consolidation.csv,
   │             phase6_city_breakeven_fee.csv, phase6_store_control_scaled.csv
   │
   ├──► src/build_app_data.py ──► data/app/ (1.38 MB committed; 18 shared files
   │                                         + 3 compact cubes) ──► app/streamlit_app.py
   │
   └──► src/build_report.py   ──► report/figures/*.png + report/report.pdf (7 pages)
```

All 18 summary CSV/JSON files read by the Streamlit dashboard are byte-for-byte identical copies of `data/processed/`, enforced by `tests/test_dashboard.py`.

---

## 6. Data Cleaning & Quality Assurance

Deterministic pipeline: [src/clean.py](src/clean.py) (`SEED = 42`), full report: [report/phase1_data_quality.md](report/phase1_data_quality.md).

### Cleaning Log (`data/processed/phase1_cleaning_log.csv`)

| Step | Issue Found | Rows Affected | Fix Applied | Rows Before | Rows After | GMV After (₹) |
| ---: | --- | ---: | --- | ---: | ---: | ---: |
| 1 | Exact duplicate rows | 1,133 | Drop exact copies, keep first | 340,249 | 339,116 | 18,24,88,139.20 |
| 2 | Inconsistent city spellings (13 → 4) | 102,281 | Map casing, whitespace & aliases (`BLR`, `Bangalore`, `Bombay`, `Gurgaon`, `Hyd`, etc.) to 4 canonical names | 339,116 | 339,116 | 18,24,88,139.20 |
| 3 | Mixed timezones (`UTC` vs `IST`) | 102,044 | Parse `legacy_pos` `...Z` as UTC and convert to IST (`+05:30`); localize naive `app` timestamps as IST | 339,116 | 339,116 | 18,24,88,139.20 |
| 4 | Duplicate `order_id`s after exact dedup | 2,569 | Verify exact match on all business fields + IST timestamp (0s diff) + clean city; keep one row (`app` over `legacy_pos`) | 339,116 | 336,547 | 18,11,02,164.32 |
| 5 | QA / test orders (`is_test=True`, `T`-prefix, `C_TEST_QA`) | 900 | Quarantine to `test_rows_quarantine.parquet` (`917` pre-dedup) | 336,547 | 335,647 | 18,11,01,264.32 |
| 6 | Separate refund rows (`<order_id>-R`, negative GMV) | 10,005 | Move to `refunds_clean.parquet`; net `refund_gmv` onto delivered parent orders | 335,647 | 325,642 | 18,11,01,264.32 |
| 7 | Integrity & enrichment checks | 0 | Join dims, derive IST columns; assert 0 orphans, 0 city mismatches, 0 promo breaches, 0 control `₹0` real fees | 325,642 | 325,642 | 18,11,01,264.32 |

*Cross-source duplicate breakdown (Step 4):* `1,547` `app+legacy_pos`, `892` `app+app` city-variant pairs, `130` `legacy_pos+legacy_pos` city-variant pairs.

*Refund profile (`refunds_clean.parquet`):* `10,005` rows totaling `−₹33,74,553.45` (`66` full 100% refunds, `9,939` partial refunds, mean refund ratio `0.6001`, exact `+6.0h` lag after parent order).

*Promo distribution:* `NONE` = `267,070`, `SAVE15` = `53,004`, `NIGHT15` = `5,568` (formula max abs error = `0.0`).

*GMV reconciliation (including cancelled orders before Phase 2 canonical rule):* `₹18,44,75,817.77` gross real orders − `₹33,74,553.45` refunds = `₹18,11,01,264.32`.

### Three Raw-Data "Anomalies" Resolved

1. **Apparent pre-launch and `night_enabled=False` night orders:** Caused by two artifacts — (a) `2,946` refund (`-R`) rows falling in `00:00–04:00 IST` due to the exact `+6.0h` lag after evening orders (`1,461` pre-launch, `632` post-launch at non-night stores, `853` post-launch at night stores), and (b) `6,901` unique real morning orders (`7,020` pre-dedup rows) stamped in `00:00–03:59 UTC` (`legacy_pos`, actually `06:00–09:59 IST`). After separating refunds and converting UTC → IST, **0** real orders fall in `00:00–04:00 IST` pre-launch or at `night_enabled=False` stores.
2. **`₹0` delivery fees in `control`:** All were refund (`-R`) rows. Among real post-launch night orders, all `14,145` control orders paid `₹25` and all `16,451` free-delivery orders paid `₹0`.
3. **`2026-11-23` spill:** All `36` rows on `2026-11-23 IST` are refund (`-R`) rows created `+6.0h` after parent orders placed on `2026-11-22`.

---

## 7. Business Definitions & Unit Economics

Pipeline: [src/metrics.py](src/metrics.py) and [sql/phase2_unit_economics.sql](sql/phase2_unit_economics.sql). Full tables: [report/phase2_unit_economics.md](report/phase2_unit_economics.md).

### Canonical Definitions & Primary Rules

- **Canonical GMV:** Excludes `CANCELLED` orders (`8,661` orders, `₹48,44,611.57` excluded).
  - **Gross GMV** = `₹17,96,31,206.20` (`316,981` delivered orders)
  - **Refunds** = `−₹33,74,553.45` (`10,005` delivered orders refunded)
  - **Net GMV** = `₹17,62,56,652.75`
- **Cancelled orders:** `₹0` revenue, `₹0` rider cost, `₹0` packaging cost.
- **Refunded orders:** `net_revenue = 22% × (GMV − discount − |refund|) + delivery_fee`; rider and packaging (`₹7`) still apply.
- **Night store fixed cost:** `₹2,300 × 16 night-enabled stores × 56 nights = ₹20,60,800.00` (all `896` store-nights included; `0` zero-order store-nights occurred; min `10`, mean `34.15` placed / `32.75` delivered, max `67` orders per store-night), spread evenly across each store-night's **delivered** night orders (`₹70.23`/order).
- **Hour bands (IST, aligned to rider cost tiers):** `Night (00-04)` (`₹58`), `Morning (06-11)` (`₹34`), `Midday (11-17)` (`₹34`), `Evening (17-22)` (`₹34`), `Late Evening (22-00)` (`₹42`).

### Night vs Day & Hour-Band Summary (`all 16 weeks`)

| Segment | Delivered | Cancelled | Gross GMV (₹) | AOV (₹) | Avg Fee (₹) | Pre-Cost / Order (₹) | Store Cost / Order (₹) | Post-Cost / Order (₹) | Total Post-Cost (₹) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Day (06–00)** | 287,638 | 7,408 | 16,56,91,051.94 | 576.04 | 15.00 | +95.03 | 0.00 | **+95.03** | **+2,73,35,395.28** |
| **Night (00–04)** | 29,343 | 1,253 | 1,39,40,154.26 | 475.08 | 11.58 | +45.87 | 70.23 | **−24.36** | **−7,14,893.05** |
| Morning (06–11) | 43,570 | 1,113 | 2,50,63,734.90 | 575.25 | 15.00 | +95.64 | 0.00 | +95.64 | +41,66,910.98 |
| Midday (11–17) | 95,816 | 2,430 | 5,53,53,008.24 | 577.70 | 15.00 | +96.22 | 0.00 | +96.22 | +92,19,690.10 |
| Evening (17–22) | 119,079 | 3,123 | 6,84,66,996.88 | 574.97 | 15.00 | +95.62 | 0.00 | +95.62 | +1,13,86,503.02 |
| Late Evening (22–00) | 29,173 | 742 | 1,68,07,311.92 | 576.13 | 15.00 | +87.83 | 0.00 | +87.83 | +25,62,291.19 |

### Night Margin Waterfall per Delivered Order (`data/app/night_waterfall.csv`)

`Goods margin (+₹99.29)` + `Delivery fee (+₹11.58)` − `Rider (−₹58.00)` − `Packaging (−₹7.00)` = **`Before store cost (+₹45.87)`** − `Fixed store cost (−₹70.23)` = **`Final margin (−₹24.36)`**.

### Night Unit Economics by City (Post-Launch Blended, Observed)

| City | Delivered | AOV (₹) | Pre-Cost / Order (₹) | Store Cost / Order (₹) | Post-Cost / Order (₹) | Total Post-Cost (₹) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Bengaluru | 10,070 | 477.32 | +46.47 | 51.16 | **−4.69** | −47,252.86 |
| Mumbai | 8,973 | 472.94 | +45.08 | 57.42 | **−12.34** | −1,10,717.87 |
| Gurugram | 5,239 | 471.39 | +44.85 | 98.34 | **−53.49** | −2,80,221.90 |
| Hyderabad | 5,061 | 478.21 | +47.12 | 101.80 | **−54.67** | −2,76,700.42 |

*(Full 20-row City × Hour-Band table is in `data/processed/phase2_by_city_hour_band.csv` and inside the Economics expander in the dashboard.)*

### Night Fee Group Comparison (Observed Post-Launch Night Orders)

| Group | Delivered | Avg Fee (₹) | Pre-Cost / Order (₹) | Order-Alloc Store Cost (₹) | Post-Cost / Order (₹) | Total Post-Cost (₹) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `control` | 13,589 | 25.00 | +59.13 | 70.30 | −11.17 | −1,51,791.18 |
| `free_delivery` | 15,754 | 0.00 | +34.43 | 70.17 | −35.74 | −5,63,101.87 |

### Sensitivity Analysis (Directional Robustness)

Across all 6 accounting scenarios, night contribution margin is **positive before store cost** and **negative after store cost**:

| Scenario | Night Pre / Order (₹) | Night Post / Order (₹) | Night Total Post (₹) | Day Total (₹) | Overall Total Post (₹) |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Primary: cancelled = ₹0 cost, refund = 22% margin loss** | +45.87 | **−24.36** | **−7,14,893.05** | 2,73,35,395.28 | 2,66,20,502.23 |
| Sens 1: cancelled incurs rider + packaging | +43.09 | −27.14 | −7,96,338.05 | 2,70,25,731.28 | 2,62,29,393.23 |
| Sens 2: full refund amount lost (100% of refund) | +35.79 | −34.44 | −10,10,511.71 | 2,49,98,862.25 | 2,39,88,350.54 |
| Sens 1+2: cancelled cost + full refund lost | +33.02 | −37.21 | −10,91,956.71 | 2,46,89,198.25 | 2,35,97,241.54 |
| Ref: refund 22% with pro-rata discount | +45.93 | −24.30 | −7,13,096.02 | 2,73,48,881.64 | 2,66,35,785.62 |
| Ref: ignore refunds completely | +48.71 | −21.52 | −6,31,513.43 | 2,79,94,417.42 | 2,73,62,903.99 |

### Overall Break-Even by Fee (Holding Observed Volume `32.75` Deliv/Store-Night Fixed)

| Fee Scenario | CM Pre / Deliv (₹) | Break-Even Deliv / Store-Night | Gap vs Actual (`32.75`) | Profit / Store-Night (₹) |
| --- | ---: | ---: | ---: | ---: |
| ₹0 (`free_delivery`) | 34.29 | 67.1 | +34.3 | −1,177.03 |
| ₹11.58 (blended actual) | 45.87 | 50.1 | +17.4 | −797.87 |
| ₹15 (day-level fee) | 49.29 | 46.7 | +13.9 | −685.80 |
| ₹25 (control night fee) | 59.29 | 38.8 | +6.0 | −358.31 |
| ₹35 | 69.29 | 33.2 | +0.4 | −30.82 |
| ₹40 | 74.29 | 31.0 | −1.8 | +132.93 |

*(Overall break-even fee at observed blended volume is `₹35.94`.)*

---

## 8. SQL Analysis — The 12 Business Questions

All 12 queries in `sql/q01_*.sql`–`sql/q12_*.sql` run live in DuckDB via [src/run_questions.py](src/run_questions.py), strictly applying [questions.md](questions.md): **delivered orders only**, **night = `00:00–04:00 IST`**, **since launch = `≥ 2026-09-28 00:00 IST`** (except Q10–Q11, which audit raw `orders.csv` directly). Full output: [report/phase3_questions.md](report/phase3_questions.md).

| # | Question | SQL File | DuckDB Answer | One-Line Takeaway |
| ---: | --- | --- | --- | --- |
| 1 | Delivered orders after cleaning (all 16 weeks) | `sql/q01_delivered_orders.sql` | **316,981** delivered orders | Excludes 8,661 cancelled, 10,005 refunds, 900 test orders, and 3,702 duplicates. |
| 2 | Net GMV by city since launch, ranked | `sql/q02_net_gmv_by_city.sql` | #1 Bengaluru: **₹3,21,23,771.74**; #2 Mumbai: **₹2,91,64,027.49**; #3 Gurugram: **₹1,70,17,372.66**; #4 Hyderabad: **₹1,68,15,852.52** | Bengaluru leads, followed closely by Mumbai; Gurugram and Hyderabad are roughly half their size. |
| 3 | Share of orders since launch that are night (%) | `sql/q03_night_share_pct.sql` | **16.89%** (29,343 of 173,726 delivered) | Nearly 1 in 6 post-launch delivered orders arrives in `00:00–04:00 IST`. |
| 4 | AOV (GMV) of night and day orders since launch | `sql/q04_aov_since_launch.sql` | Night: **₹475.08** \| Day: **₹575.30** | Night baskets are ~₹100 smaller, compressing goods margin before fixed costs. |
| 5 | On-time % (≤ promised min) night vs day since launch | `sql/q05_on_time_pct.sql` | Night: **80.31%** \| Day: **66.58%** | Higher night on-time % reflects the longer 15-min promise vs 10 min daytime. |
| 6 | Contribution margin/order night vs day since launch | `sql/q06_cm_per_order_since_launch.sql` | Night: **−₹24.36** (pre +₹45.87) \| Day: **₹94.88** | Night covers variable costs (+₹45.87) but ₹70.23/order of fixed store cost pushes it negative. |
| 7 | City with most negative CM per night order | `sql/q07_worst_night_city.sql` | **Hyderabad** (−₹54.67/order; total −₹2,76,700.42) | Lowest night volume spreads the same ₹5,15,200 fixed store cost across fewest deliveries. |
| 8 | Night repeat rate (≥2 delivered night orders since launch) | `sql/q08_night_repeat_rate.sql` | **85.72%** (7,687 of 8,968 night customers) | More than 5 in 6 customers who try night delivery reorder at night within 8 weeks. |
| 9 | Refund rate (refunded GMV % of GMV) night vs day since launch | `sql/q09_refund_rate_since_launch.sql` | Night: **2.72%** \| Day: **1.81%** | Night refunds take a ~50% larger bite out of GMV than day. |
| 10 | Duplicate order rows removed | `sql/q10_duplicates_removed.sql` | **3,702** total (1,133 exact + 2,569 partial/cross-source) | Cross-source duplicates matched 100% after city & IST fixes. |
| 11 | Raw rows stamped in UTC | `sql/q11_raw_utc_rows.sql` | **102,224** raw rows (30.04% of 340,249; 102,044 after exact dedup) | All `legacy_pos` rows end in `'Z'`; converting to IST eliminates false night orders. |
| 12 | Experiment: night delivered orders/assigned user & % lift | `sql/q12_experiment_night_orders.sql` | `free_delivery`: **0.7467** \| `control`: **0.6501** \| Lift: **+14.85%** | Cumulative lift looks positive, but weekly tracking shows it decayed to ~0% by W8. |

*Distinction check:* Q6 daytime CM since launch is `₹94.88` (8 post-launch weeks) vs all-16-week `₹95.03`.

---

## 9. Experimentation & Statistical Methodology

Pipeline: [src/experiment.py](src/experiment.py) (`SEED = 42`, `N_BOOT = 2000`) and [sql/phase4_experiment.sql](sql/phase4_experiment.sql). Full output: [report/phase4_experiment.md](report/phase4_experiment.md).

Two **separate** causal questions were analysed using distinct methods:

### Part A: Free-Delivery Fee Waiver (Customer-Level Randomised Experiment)

- **Unit of analysis:** Assigned customer (`N = 42,000`: `20,902` `control`, `21,098` `free_delivery`), including zero-order customers (`4,420` overall, `5,648` day, `33,032` night).
- **Randomisation checks:**
  - **Sample Ratio Mismatch (SRM):** `50.233%` treatment vs 50% expected (`χ² = 0.9147`, `p = 0.3389`) → **PASS**.
  - **City balance:** `χ² = 2.4062` (`df = 3`, `p = 0.4925`) → **PASS**.
  - **Pre-period & tenure balance:**

| Variable | Control Mean | Treatment Mean | Diff (T−C) | SMD | p-value |
| --- | ---: | ---: | ---: | ---: | ---: |
| Customer tenure (days at launch) | 256.5688 | 253.6172 | −2.9516 | −0.0255 | 0.0088 |
| Pre-period conversion (≥1 deliv) | 0.8577 | 0.8682 | +0.0105 | +0.0306 | 0.0017 |
| Pre-period delivered orders/customer | 3.4141 | 3.4076 | −0.0065 | −0.0021 | 0.8257 |
| Pre-period gross GMV/customer (₹) | 1,972.9106 | 1,961.7794 | −11.1312 | −0.0061 | 0.5337 |
| Pre-period CM/customer (₹) | 325.9711 | 323.3703 | −2.6008 | −0.0083 | 0.3934 |
| Pre-period AOV (₹/deliv order) | 577.8675 | 575.7114 | −2.1560 | — | 0.1379 |
| Pre-period CM (₹/deliv order) | 95.4772 | 94.8975 | −0.5797 | — | 0.0742 |

- **Estimation methods:** Welch t-tests, **CUPED** pre-period covariate adjustment (reducing variance by `28.1%` on overall CM, `30.0%` on day CM, `40.1%` on day order frequency), **delta-method** and **2,000-rep customer-bootstrap** 95% CIs for all 6 ratio metrics, and **Benjamini–Hochberg FDR** + **Bonferroni** multiple-testing corrections.
- **Fixed store cost allocation:** Split equally per assigned customer (`₹20,60,800 / 42,000 = ₹49.07`/customer) for causal comparison so fixed cost cancels in `T − C`. Order-allocated shares (`₹52.40`/cust in `free_delivery` vs `₹45.70`/cust in `control`) are shown only for transparency and are **not** used causally because they penalise the arm placing more orders.

#### Headline Experiment Effects (CUPED & Delta Method)

| Segment | Metric | Control | Treatment | Diff (T−C) | 95% CI | p (raw) | q (BH) | p (Bonf) |
| --- | --- | ---: | ---: | ---: | --- | ---: | ---: | ---: |
| Night (00–04) | CM pre fixed / assigned cust (₹) | 38.440 | 25.711 | **−12.729** | [−14.342, −11.116] | <0.0001 | <0.0001 | <0.0001 |
| Night (00–04) | Conversion (≥1 deliv order) | 0.212 | 0.215 | +0.003 | [−0.004, +0.011] | 0.3877 | 0.5286 | 1.0000 |
| Night (00–04) | Delivered orders / assigned cust | 0.650 | 0.747 | **+0.097** | [+0.067, +0.126] | <0.0001 | <0.0001 | <0.0001 |
| Night (00–04) | AOV gross (₹ / deliv order) | 474.543 | 475.536 | +0.993 | [−4.206, +6.193] | 0.7081 | 0.7372 | 1.0000 |
| Night (00–04) | CM pre fixed (₹ / deliv order) | 59.130 | 34.429 | **−24.701** | [−25.862, −23.541] | <0.0001 | <0.0001 | <0.0001 |
| Day (06–00) | CM / assigned cust (₹) | 322.961 | 329.365 | +6.404 | [+1.409, +11.400] | 0.0120 | 0.0300 | **0.1797** |
| Day (06–00) | Conversion (≥1 deliv order) | 0.867 | 0.864 | −0.003 | [−0.009, +0.004] | 0.4310 | 0.5387 | 1.0000 |
| Day (06–00) | Delivered orders / assigned cust | 3.419 | 3.456 | +0.037 | [−0.009, +0.082] | 0.1119 | 0.1679 | 1.0000 |
| Overall | CM pre fixed / assigned cust (₹) | 361.401 | 355.076 | **−6.325** | [−11.566, −1.084] | 0.0180 | 0.0386 | **0.2702** |
| Overall | Conversion (≥1 deliv order) | 0.896 | 0.894 | −0.002 | [−0.008, +0.004] | 0.5282 | 0.6094 | 1.0000 |
| Overall | Delivered orders / assigned cust | 4.069 | 4.203 | **+0.133** | [+0.079, +0.187] | <0.0001 | <0.0001 | <0.0001 |

*Total treated-arm incremental impact (`21,098` customers):* **−₹2,68,557.58** night CM pre-fixed; **−₹1,33,442.36** overall CM pre-fixed.

#### Weekly Novelty Effect (Night Orders & Margin)

| Exp Week | Week Start | Control Orders/Cust | Free Delivery Orders/Cust | Rel Lift (%) | Night CM Diff (₹/Cust) |
| ---: | --- | ---: | ---: | ---: | ---: |
| 1 | 2026-09-28 | 0.0794 | 0.1084 | **+36.57%** | −0.84 |
| 2 | 2026-10-05 | 0.0789 | 0.1003 | +27.19% | −1.26 |
| 3 | 2026-10-12 | 0.0851 | 0.0954 | +12.05% | −1.78 |
| 4 | 2026-10-19 | 0.0790 | 0.0904 | +14.42% | −1.59 |
| 5 | 2026-10-26 | 0.0801 | 0.0883 | +10.19% | −1.71 |
| 6 | 2026-11-02 | 0.0815 | 0.0917 | +12.51% | −1.63 |
| 7 | 2026-11-09 | 0.0819 | 0.0880 | +7.47% | −1.78 |
| 8 | 2026-11-16 | 0.0843 | 0.0842 | **−0.03%** | −2.15 |

- `night_orders_per_cust`: WLS slope = `−0.00334`/week (`p = 0.0018`), clustered OLS slope = `−0.00337`/week (`p < 0.0001`).
- `night_cm_per_cust`: WLS slope = `−0.13496`/week (`p = 0.0074`), clustered OLS slope = `−0.13603`/week (`p < 0.0001`).

### Part B: Night Launch Effect (Non-Randomised Store Difference-in-Differences)

Compares `16` night-enabled stores (`treat = 1`) vs `12` day-only stores (`treat = 0`) across `W1–W8` pre vs `W9–W16` post, with store-clustered SEs and a two-way fixed-effects (`C(store_id) + C(order_date_ist)`) verification:

| Outcome (per store-day) | Ctrl Pre | Ctrl Post | Treat Pre | Treat Post | DiD Estimate | 95% CI | p (cluster) | p (TWFE) |
| --- | ---: | ---: | ---: | ---: | ---: | --- | ---: | ---: |
| All-hours delivered orders | 91.24 | 91.68 | 91.46 | 125.13 | **+33.23** | [27.93, 38.53] | <0.0001 | <0.0001 |
| All-hours gross GMV (₹) | 52,614.28 | 52,626.84 | 52,757.37 | 68,793.05 | +16,023.12 | [13,518.57, 18,527.67] | <0.0001 | <0.0001 |
| All-hours net GMV (₹) | 51,632.24 | 51,650.39 | 51,828.98 | 67,424.06 | +15,576.94 | [13,151.93, 18,001.95] | <0.0001 | <0.0001 |
| All-hours CM pre fixed (₹) | 8,676.50 | 8,667.62 | 8,711.28 | 10,291.02 | +1,588.63 | [1,330.52, 1,846.74] | <0.0001 | <0.0001 |
| All-hours CM post fixed (₹) | 8,676.50 | 8,667.62 | 8,711.28 | 7,991.02 | **−711.37** | [−969.48, −453.26] | <0.0001 | <0.0001 |
| Day-only delivered orders | 91.24 | 91.68 | 91.46 | 92.38 | +0.48 | [−0.73, +1.69] | 0.4347 | 0.4449 |
| Day-only gross GMV (₹) | 52,614.28 | 52,626.84 | 52,757.37 | 53,234.84 | +464.91 | [−184.38, +1,114.21] | 0.1605 | 0.1699 |
| Day-only CM (₹) | 8,676.50 | 8,667.62 | 8,711.28 | 8,788.89 | +86.50 | [−22.45, +195.45] | 0.1197 | 0.1280 |

*Pre-launch parallel-trends tests (W1–W8):* `all_deliv` (`p = 0.4192`), `all_cm_pre` (`p = 0.8842`), `day_deliv` (`p = 0.4192`) — all **PASS**.

---

## 10. Key Business Findings

### Important Methodological Correction: Control-Only City Break-Even at ₹25

An earlier Phase 2 table (`phase2_city_breakeven.csv`) multiplied **actual blended night volume** (which includes `free_delivery` orders boosted by the `₹0` waiver) by the `₹25`-fee margin, falsely showing Mumbai at `+₹11,932.13` (above break-even). **Caught by the user**, this was replaced with `phase2_city_breakeven_control_scaled.csv`, scaling **control-only (`₹25` paying group)** night delivered orders per assigned customer to all customers in each city:

| Window | City | Projected Deliv / S-N | Break-Even / S-N | Gap | Fixed Cost (₹) | Projected Profit (₹) | Breaks Even? |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| All 8 wks (`W1–W8 post`) | Bengaluru | 42.64 | 39.1 | +3.54 | 5,15,200 | **+46,640.40** | Yes |
| All 8 wks (`W1–W8 post`) | Mumbai | 36.70 | 39.0 | −2.31 | 5,15,200 | **−30,530.25** | **No** |
| All 8 wks (`W1–W8 post`) | Hyderabad | 21.47 | 37.6 | −16.17 | 5,15,200 | −2,21,347.21 | No |
| All 8 wks (`W1–W8 post`) | Gurugram | 21.10 | 39.6 | −18.52 | 5,15,200 | −2,40,784.30 | No |
| All 8 wks (`W1–W8 post`) | **ALL 4 CITIES** | 30.48 | 38.9 | −8.42 | 20,60,800 | **−4,46,021.36** | No |
| **Steady state (`W5–W8`)** | **Bengaluru** | **42.80** | **39.9** | **+2.92** | 2,57,600 | **+18,841.47** | **Yes** |
| **Steady state (`W5–W8`)** | **Mumbai** | **37.30** | **37.9** | **−0.57** | 2,57,600 | **−3,876.37** | **No** |
| **Steady state (`W5–W8`)** | **Hyderabad** | **21.68** | **37.4** | **−15.72** | 2,57,600 | **−1,08,245.51** | **No** |
| **Steady state (`W5–W8`)** | **Gurugram** | **21.13** | **39.5** | **−18.41** | 2,57,600 | **−1,19,953.75** | **No** |
| **Steady state (`W5–W8`)** | **ALL 4 CITIES** | **30.73** | **38.7** | **−8.02** | 10,30,400 | **−2,13,234.16** | **No** |

### Stress-Test: City Sensitivity at ₹25 & Break-Even Fee (`W5–W8` Steady State)

| City | Primary Profit (₹/4w) | Sens 1: Cancelled Cost (₹/4w) | Sens 2: Full Refund Lost (₹/4w) | Sens 1+2 Both (₹/4w) | Exact Break-Even Fee (₹) |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Bengaluru** | **+18,841.47** | **+6,898.48** | **−30,272.93** | −42,215.93 | **₹21.07** |
| **Mumbai** | −3,876.37 | −14,386.96 | −49,294.11 | −59,804.70 | **₹25.93** |
| Hyderabad | −1,08,245.51 | −1,13,442.72 | −1,30,655.32 | −1,35,852.53 | ₹69.59 |
| Gurugram | −1,19,953.75 | −1,26,265.89 | −1,46,806.63 | −1,53,118.77 | ₹75.68 |

### Hub Consolidation Check (`Gurugram` & `Hyderabad`, `4 → 2 or 1` Hubs, `W5–W8`)

| City | Hubs | Retention | Deliv / Hub-Night | Break-Even | 4-Wk Store Cost (₹) | 4-Wk Profit (₹) | Breaks Even? |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Gurugram | 2 | 100% / 85% / 70% | 42.26 / 35.92 / 29.58 | 39.5 | 1,28,800 | +8,848 / −11,799 / −32,447 | Yes / No / No |
| Gurugram | 1 | 100% / 85% / 70% | 84.51 / 71.83 / 59.16 | 39.5 | 64,400 | +73,248 / +52,601 / +31,953 | Yes / Yes / Yes |
| Hyderabad | 2 | 100% / 85% / 70% | 43.37 / 36.86 / 30.36 | 37.4 | 1,28,800 | +20,565 / −1,840 / −24,244 | Yes / No / No |
| Hyderabad | 1 | 100% / 85% / 70% | 86.74 / 73.73 / 60.72 | 37.4 | 64,400 | +84,965 / +62,560 / +40,156 | Yes / Yes / Yes |

---

## 11. Recommendations & Business Impact

1. **End free night delivery immediately and charge ₹25** (consider testing ₹29–₹35 where feasible).
2. **Keep night delivery in Bengaluru — conditional on refund loss.** Profitable under the primary rule (`+₹18,841/4 wks`) and Sens 1 (`+₹6,898/4 wks`), but flips negative if Zippto loses 100% of refunded value (`−₹30,273/4 wks`).
3. **Run a 4-week trial in Mumbai at ₹25+.** Keep only if volume reaches **38+ delivered orders/store-night** (`40+` if cancelled orders carry rider & packaging costs); exact break-even fee is `₹25.93`.
4. **Pause night delivery in Gurugram and Hyderabad** unless a 1–2 hub store pilot proves the 15-minute delivery promise holds with **85–100% order retention**.

*Scope note:* Only the fee waiver was tested in a randomised experiment. The city-by-city plan is based on observed demand projected at `₹25`, not separate city-level experiments.

**What would change the decision:** Mumbai hits `38+` orders/store-night at `₹25+` (`40+` under Sens 1); full-refund liability confirmed (Bengaluru needs `₹30–₹35` or exit); hub pilot succeeds at 15-min SLA; night rider pay drops by `₹15` or fee exceeds `₹36` (making 4-city blended volume break even); post-festive data proving sustained habit lift.

---

## 12. Streamlit Dashboard Features

Built with [app/streamlit_app.py](app/streamlit_app.py), reusable UI helpers in [app/components.py](app/components.py), a single stylesheet [app/styles.css](app/styles.css), shared KPI logic in [src/dashboard_metrics.py](src/dashboard_metrics.py), and light theme [.streamlit/config.toml](.streamlit/config.toml) (`primaryColor = "#1663F6"`). Backed by `data/app/` (**`1.38 MB`** committed for fast Streamlit Community Cloud loading).

### Six Pages (Top Dark-Pill Navigation)

1. **Overview:** Striped-blue night margin waterfall (`+₹99.29 → −₹24.36`), SVG semicircle `Gross GMV by city` arc (`₹17.96 Cr`, dotted-leader legend in crores, no inner box), pink stepped weekly lift chart, green hour dot-matrix chart, gradient insight card linking to `Decision`, and 4 filtered KPI cards (`Repeat rate`, `AOV`, `Margin per order`, `On-time %`). Fixed cards clearly state `"Fixed"` and **why**.
2. **Decision:** Three spaced decision lines, three evidence cards (headline + chart), four `Engine Load`-style city gauges (`Projected, weeks 5-8, fixed`) with break-even tick markers and status pills (`Keep, check refunds`, `4-week trial`, `Pause`), floating soft-row City snapshot table keeping every column + matching pills, and Risks / Triggers rows.
3. **Drill-down:** Clickable 4-city selector card strip (left-aligned, blue active border, respects all active filters) → `Store` dropdown → city margin chart, store orders chart, `Store breakdown` table (`16px` gap), and hourly orders & margin charts.
4. **Economics:** Projected `₹25` night profit chart, alternative accounting rules bar chart (stacking full-width on narrow screens), hub consolidation table, collapsed full City × Hour-Band table, and collapsed methodology notes.
5. **Experiment:** Plain-English 42,000-customer RCT summary table, straight-line `Fee test trend` chart (no smoothing, separated end pills, `W1–W8` marker selector defaulting to `W8`, compact dark 2-line tooltip), store DiD chart, and collapsed technical balance/CI/regression tables.
6. **Data & Questions:** Full wrapped Indian-formatted 12-question answer table, 4 data-quality KPI cards, step-by-step cleaning log, and collapsed SQL query viewer (`q01–q12`).

### Design, Filtering & Usability Highlights

- **Visual style:** Subtle `#EEF6F1 → #F4F5F5` page gradient, crisp `#FFFFFF` cards & chart backgrounds, thin `1px solid #D4D4D8` borders with very soft shadows, bespoke owl-and-crescent emblem ([app/assets/zippto_logo.png](app/assets/zippto_logo.png)), `Geist`/`Inter` body font, `JetBrains Mono` strictly on large KPI values and `td.num` cells (uppercase `th.num` headers keep body font), equal-height card rows (`diff: 0` at `1366px`), Indian lakh/crore currency formatting (`₹` and `L`/`Cr` axes, never `k`/`M`), `"store cost"` wording throughout, and `fixedrange=True` on both axes of all 14 Plotly charts (no accidental drag-to-zoom; hover tooltips kept).
- **Filter behaviour:** Top filter row (`City`, `Hour band (IST)`, `Week range W1–W16`, `Night fee group`) uses `#1663F6` tags/slider, treats empty as `"All"`, persists across page switches via `st.session_state` backing keys, updates the header scope pill (including `Night fee group`), handles empty results safely, and **hides** on all four fixed pages (`Decision`, `Economics`, `Experiment`, `Data & Questions`) with the note: *"These results use a fixed period, so filters are on Overview and Drill-down."*
- **Plain English & accessibility:** Emojis and developer jargon removed; technical terms (`SRM`, `CUPED`, `DiD`, `SUTVA`) explained plainly or placed in collapsed expanders; refund rate explicitly distinguished by **order count** (`4.62%` night vs `2.99%` day) and **GMV value** (`2.72%` night vs `1.81%` day).
- **Responsive layout:** Verified at `1366px` and `760px` (`docOverflow=0`); gauges, city cards, and small KPIs wrap cleanly to 2×2 grids; wide tables scroll horizontally inside card borders.

---

## 13. PDF Report & Executive CFO Memo

Generated by [src/build_report.py](src/build_report.py) using ReportLab with matplotlib's bundled `DejaVuSans` TTF (supporting `₹`, `−`, `χ`, `²`, `≥`, `→`) and 3 embedded charts in `report/figures/`. Output: **[report/report.pdf](report/report.pdf)** (**7 balanced pages**):

- **Page 1:** Exact one-page **Executive CFO Memo** (two separate decisions, 3 numbered evidence points, city snapshot table, refund/sensitivity & hub considerations, risks, triggers).
- **Page 2:** Phase 1 data quality table + Phase 2 canonical GMV, margin build-up, hour-band chart (`fig1_hour_band_cm.png`), sensitivities.
- **Page 3:** Full Hour Band × City margin table + break-even chart (`fig3_city_breakeven_rs25.png`) + fee break-even + corrected control-scaled city break-even.
- **Page 4:** All 12 DuckDB business questions & answers table (with raw-vs-dedup and since-launch distinctions).
- **Page 5:** Verbatim DuckDB SQL queries (`q01–q12`) in a 2-column grid.
- **Page 6:** Phase 4 experiment readout (`fig2_novelty_and_did.png`), balance table, CUPED + delta/bootstrap effects, store DiD, parallel trends.
- **Page 7:** Recommendation stress-tests (hub consolidation + city sensitivity at `₹25`), limitations, and AI judgment summary built from `AI_LOG.md`.

---

## 14. Project Structure

```text
.
├── .streamlit/config.toml        # Light theme and #1663F6 accent
├── app/
│   ├── assets/zippto_logo.png    # Bespoke owl-crescent brand emblem
│   ├── components.py             # Reusable Bento cards, SVG charts & Plotly helpers
│   ├── streamlit_app.py          # 6-page Streamlit dashboard
│   └── styles.css                # Single stylesheet
├── data/
│   ├── app/                      # Committed compact files (1.38 MB; 18 shared + 3 cubes)
│   ├── processed/                # Gitignored cleaned Parquet & summary CSV/JSON outputs
│   └── raw/                      # Gitignored downloaded raw CSV/JSON files
├── notebooks/                    # Reserved directory for exploratory notebooks
├── report/
│   ├── figures/                  # fig1_hour_band_cm.png, fig2_novelty_and_did.png, fig3_city_breakeven_rs25.png
│   ├── phase1_data_quality.md
│   ├── phase2_unit_economics.md
│   ├── phase3_questions.md
│   ├── phase4_experiment.md
│   └── report.pdf                # 7-page report (1-page CFO memo on Page 1)
├── sql/                          # phase2, phase4, and q01..q12 DuckDB SQL files
├── src/
│   ├── download.py               # Downloads & extracts dataset v1.1 into data/raw/
│   ├── clean.py                  # Deterministic cleaning pipeline (seed = 42)
│   ├── metrics.py                # Unit economics, sensitivities, hour bands & break-even
│   ├── run_questions.py          # Executes q01–q12 in DuckDB
│   ├── experiment.py             # RCT balance, CUPED, bootstrap, novelty & DiD
│   ├── challenge_check.py        # City sensitivity & hub consolidation stress-tests
│   ├── dashboard_metrics.py      # Shared KPI aggregation & Indian formatting
│   ├── build_app_data.py         # Builds data/app/ cubes & copies 18 shared files
│   ├── build_report.py           # Generates figures & report/report.pdf
│   └── audit_*.py                # Early one-off raw-data audit scripts
├── tests/
│   ├── test_clean.py             # 7 data quality assertions
│   ├── test_metrics.py           # 5 unit economics & DuckDB SQL assertions
│   ├── test_questions.py         # 3 Q1–Q12 DuckDB vs pandas assertions
│   ├── test_experiment.py        # 5 RCT, CUPED & DiD assertions
│   └── test_dashboard.py         # 8 dashboard, sync & in-app control assertions
├── AI_LOG.md                     # Lightweight log of minor dev/AI notes
├── questions.md                  # Official 12 business questions (from v1.1)
├── requirements.txt              # Python dependencies
└── README.md                     # Complete project documentation (this file)
```

---

## 15. Installation & How to Run

### 1. Install dependencies

```bash
python -m pip install -r requirements.txt
```

### 2. Rebuild the entire pipeline from a clean clone

```bash
python src/download.py
python src/clean.py
python src/metrics.py
python src/run_questions.py
python src/experiment.py
python src/challenge_check.py
python src/build_app_data.py
python src/build_report.py
```

### 3. Run all 28 verification tests

```bash
python tests/test_clean.py
python tests/test_metrics.py
python tests/test_questions.py
python tests/test_experiment.py
python tests/test_dashboard.py
```

### 4. Run the dashboard locally

```bash
streamlit run app/streamlit_app.py
```

*(For Streamlit Community Cloud, point the app entrypoint to `app/streamlit_app.py`; it reads only the committed `1.38 MB` files in `data/app/`.)*

---

## 16. Testing & Validation

Last verified run: **28 / 28 tests passed** across 5 scripts.

| Suite | Count | What It Checks |
| --- | ---: | --- |
| `tests/test_clean.py` | 7 | Output existence, order uniqueness, no test/refund rows, city/IST standardization, night/fee rules, refund reconciliation, numeric bounds, FK integrity & audit log |
| `tests/test_metrics.py` | 5 | Canonical GMV excludes cancelled, cancelled/refunded primary rules, fixed store cost (`₹20,60,800`) spread over delivered orders, live DuckDB SQL match (`< ₹0.02`) |
| `tests/test_questions.py` | 3 | All 12 `.sql` files run live in DuckDB, cross-checked against pandas, `phase3_answers.csv` has 12 rows |
| `tests/test_experiment.py` | 5 | `N = 42,000` customer panel incl. zero-order users, `assigned share` cancels in `T − C`, DuckDB SQL match, multiple-testing & DiD sanity |
| `tests/test_dashboard.py` | 8 | `data/app/` `< 5 MB` (`1.38 MB`), unfiltered/filtered KPIs match reports & raw orders, control-scaled Mumbai break-even, **18 shared files byte-identical** to `data/processed/`, Indian formatting & clean copy, Python compile check, and `test_controls_and_persistence_in_app` (`AppTest` checks `19,569` combo, `Night fee group`, `SHYD00`, `W1`, hidden filters on 4 fixed pages, saved selections intact, zero `"rent"` / `"store rent"`, lakh/crore axis helper) |

**Visual & browser QA (recorded during development):** Live headless Chrome DevTools Protocol checks verified all 6 pages at `1366px` and `760px` (`docOverflow=0`, `overflow=[]`, `diff: 0` card-row heights at `1366px`, `JetBrains Mono` + `₹` glyph rendering, `#1663F6` tags/slider, `#EEF6F1 → #F4F5F5` page gradient, `#FFFFFF` cards/charts, zero leftover `#FAFAFA` plot rects), and all 7 pages of `report/report.pdf` were visually inspected. *(Live screenshot files are kept outside the repository and are not committed.)*

---

## 17. Limitations, Assumptions & Statistical Cautions

- **City split is a projection, not separate RCTs:** Assumes free-delivery customers order at the `₹25` paying-group rate in each city.
- **Refund-rate basis & sensitivity:** By order count, **`4.62%`** of night orders receive a refund (`1,357 / 29,343`) vs **`2.99%`** daytime (`4,320 / 1,44,383`). By GMV value (Question 9), refunded value is **`2.72%`** at night vs **`1.81%`** daytime (most refunds are partial). Bengaluru turns negative at `₹25` if full refunded value is lost.
- **Interference / SUTVA & contamination:** Both arms share `240` riders and `16` night stores; household members in opposite arms could share accounts.
- **Short festive window:** Post-launch (`2026-09-28` to `2026-11-22`) lasts 8 weeks and overlaps the Indian festive season (Navratri/Diwali), so it cannot measure long-term habit or churn.
- **Store DiD limits:** Non-random selection of `16` night-enabled stores, small cluster count (`28` stores, `G < 30`), potential spillover to day-only stores, and blended post-launch fee groups.
- **No session data:** Conversion uses assigned customers, not app visits.
- **Boundary refund lag:** Exact `+6.0h` refund lag means ~1 hour of orders on `2026-11-22` night (`~23:03–23:59 IST`) could still receive refunds past the `2026-11-23 05:03 IST` export cutoff (~`0.05%` of post-launch orders).
- **Missing store location data:** `stores.csv` has no coordinates or delivery radius, so the 15-minute night SLA cannot be validated before consolidating hubs.
- **Small baseline imbalances & multiple testing:** Pre-period conversion (`p = 0.0017`, `+1.05 pp`, `SMD = +0.0306`) and tenure (`p = 0.0088`, `−2.95 days`, `SMD = −0.0255`) are statistically detectable at `N = 42,000` despite tiny SMDs (`< 0.04`). The daytime CM lift (`+₹6.40/cust`, `p = 0.0120`, `q_BH = 0.0300`) does **not** survive Bonferroni (`p = 0.1797`) and daytime order frequency is not significant (`p = 0.1119`), so it is reported cautiously.
- **Minor wording note:** `src/experiment.py` and `report/phase4_experiment.md` still contain `"fixed rent"` / `"allocated rent share"` in two explanatory lines; all dashboard pages, `phase3_answers.csv`, and `report/report.pdf` use `"store cost"`.
- **Single-command orchestrator & walkthrough:** Phase 7 bonus analyses (cross-daypart habit study, 4-week demand forecast, optional chat) and Phase 8 deliverables (`WALKTHROUGH.md`, clean-clone single-command wrapper) are **not yet built**.

---

## 18. Future Improvements

- Run a controlled **4-week Mumbai trial at `₹25` (and test `₹29–₹35`)** tracking steady-state orders/store-night and actual refund liability.
- Confirm internal accounting policy on **refund cost absorption** (22% goods margin vs 100% full refund) before locking Bengaluru's go/no-go.
- Collect **store coordinates / delivery radius** before piloting 1–2 hub stores in Gurugram or Hyderabad.
- Add **session-level tracking** to separate visit lift from checkout conversion lift.
- Add a single rebuild wrapper script and Phase 7 bonus forecasting / cross-daypart habit analysis.
- Align the two remaining `"fixed rent"` phrases in `src/experiment.py` and `report/phase4_experiment.md` to `"store cost"`.

---

## 19. AI Assistance & Project Ownership

AI (Antigravity and Claude) helped write the code, analysis scripts, DuckDB SQL queries, automated tests, PDF report, and Streamlit dashboard. The project owner ran the project, confirmed the Phase 2 primary accounting rules, directed the dashboard design through several revisions, obtained the missing 12 business questions (`v1.1`), caught the Mumbai blended-volume break-even error, and pushed the repository.

Key corrections discovered during the build (minor tooling and styling observations are logged in [AI_LOG.md](AI_LOG.md)):

- **Initial AI-written prompt error** *(caught by raw-data audit scripts)*: claimed real night orders existed before launch and at non-night stores; auditing showed these were `2,946` `-R` refund rows and `6,901` unique UTC `legacy_pos` morning orders.
- **Mumbai break-even error** *(caught by the user)*: earlier blended-volume table falsely showed Mumbai profitable at `₹25` (`+₹11,932.13`); fixed with control-only scaled projection (`−₹3,876.37` / 4 weeks in `W5–W8`).
- **Phase 2 draft rule mismatch** *(caught during user rule confirmation)*: rebuilt `src/metrics.py`, SQL, and tests to match the approved cancelled/refund/fixed-cost rules.
- **Question 8 prose error** *(caught by checking DuckDB output)*: `7,687` of `8,968` night customers was initially called `"Almost 3 in 4"`, fixed to `"More than 5 in 6"`.
- **Filter state & fixed-page confusion** *(caught during user-requested control audit)*: added persistent `st.session_state` backing keys, hid filter rows with an explanatory note on all four fixed pages, added `Night fee group` to the scope label, and added in-app `AppTest` verification.
