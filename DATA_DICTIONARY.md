# Data Dictionary & Metric Definitions — Zippto Night Owl

Single reference defining every canonical table, column, time boundary, accounting scenario, and business metric across SQL, Python, Streamlit, and `report/report.pdf`.

---

## 1. Global Boundaries & Definitions

| Term | Canonical Definition |
| --- | --- |
| **Timezone** | `Asia/Kolkata` (IST, UTC+05:30). `legacy_pos` timestamps ending in `Z` are parsed as UTC and converted to IST before deduplication or hour-band assignment. |
| **Night** | `00:00` inclusive to `04:00` exclusive IST (`order_hour_ist IN (0, 1, 2, 3)`). |
| **Day** | Everything else (`06:00` inclusive to `00:00` exclusive IST). Hours `04:00–05:59 IST` are closed (0 real orders). |
| **Dataset weeks (`W1–W16`)** | 16 full IST weeks from `2026-08-03` (`W1`) to `2026-11-22` (`W16`). `W1–W8` = pre-launch; `W9–W16` = post-launch. |
| **Experiment launch weeks (`1–8`)** | `Launch W1` starts `2026-09-28` (`= W9`), through `Launch W8` starting `2026-11-16` (`= W16`). |
| **Since launch / post-launch** | `order_date_ist >= 2026-09-28` (IST). |
| **Hour bands** | `Night (00-04)` (₹58 rider), `Morning (06-11)` (₹34), `Midday (11-17)` (₹34), `Evening (17-22)` (₹34), `Late Evening (22-00)` (₹42). |
| **Canonical GMV** | Excludes `CANCELLED` orders (`8,661` orders, `₹48,44,611.57` excluded). **Gross GMV** = sum(`gmv`) on `DELIVERED` orders. **Net GMV** = Gross GMV + `refund_gmv` (`refund_gmv <= 0`). |

---

## 2. Core Analytical Tables

| Table | Rows | Grain | Purpose |
| --- | ---: | --- | --- |
| `orders_clean.parquet` | 325,642 | 1 row per real `order_id` | Deduplicated, IST-converted, canonical-city orders (no test or `-R` refund rows) |
| `refunds_clean.parquet` | 10,005 | 1 row per refund (`<order_id>-R`) | Negative GMV adjustments linked to `DELIVERED` parent orders (`+6.0h` exact lag) |
| `orders_with_economics.parquet` | 325,642 | 1 row per real `order_id` | Primary unit economics attached (`net_revenue`, `cm_pre_night_cost`, `night_store_cost_applied`, `cm_post_night_cost`) |
| `store_night_fact.parquet` | 896 | 1 row per `store_id × order_date_ist` (16 × 56) | Complete eligible night-enabled store-night financial fact table (incl. zero-order / zero-delivery nights with `NaN` per-order CM) |
| `customer_experiment_panel.parquet` | 42,000 | 1 row per assigned `customer_id` | Intention-to-treat panel including zero-order customers, pre-period covariates & both fixed-cost allocations |
| `data/app/cube_orders.parquet` | compact | week × city × store × hour_band × hour × group | Powers live filtered dashboard KPIs and drill-downs |
| `data/app/cust_repeat_cube.parquet` | compact | city × hour_band × week × group × cust_int | Exact repeat-rate deduplication under any filter combination |
| `bonus1_risk_set_cohorts.csv` | 4 | Adoption week (`Launch W1–W4`) | Risk-set matched DiD daytime deltas on identical 28-day calendar windows (zero look-ahead bias) |
| `bonus2_backtest_daily.csv` | 112 | Rolling-origin city-day (`origins 28,35,42,49 × 7d`) | Out-of-sample predictions for Seasonal Naive, ETS, and Ridge |
| `bonus2_history_and_forecast.csv` | 420 | Date × (`4 cities + ALL 4 CITIES`) | Actual history + blended forecast + conditional `₹25` weekday profile + **circular 7d joint block-bootstrap** 80%/95% intervals |

*Compact committed bundle:* `data/app/` contains **`44` files (`1.58 MB`)** synced byte-for-byte with `data/processed/`.

---

## 3. Official Accounting Scenarios (`src/accounting.py`)

| Code | Scenario Key | Net Revenue Formula (Delivered Orders) | Night CM Post / Order | Night Total Post | Worst City (Q7) |
| :---: | --- | --- | ---: | ---: | --- |
| **A** | `literal_cost_sheet` | `22% × (GMV − discount) + delivery_fee` | −₹21.52 | −₹6,31,513.43 | Hyderabad (−₹52.14) |
| **B** | `refund_adjusted` *(Primary)* | `22% × (GMV − discount − \|refund\|) + delivery_fee` | −₹24.36 | −₹7,14,893.05 | Hyderabad (−₹54.67) |
| **C** | `full_refund_liability` | `22% × (GMV − discount) + delivery_fee − \|refund\|` | −₹34.44 | −₹10,10,511.71 | Hyderabad (−₹63.64) |

*Cancelled orders:* `₹0` revenue, `₹0` rider cost, `₹0` packaging cost under A/B/C (sensitivity `Sens 1` adds rider + ₹7 packaging on cancelled orders). *Fixed night store cost:* `₹2,300 × 16 stores × 56 nights = ₹20,60,800.00` across all 3 scenarios.

---

## 4. Metric Formulas & Denominators

- **AOV (gross):** `SUM(gmv on DELIVERED) / COUNT(DELIVERED)`
- **On-time %:** `COUNT(delivered_minutes <= promised_minutes on DELIVERED) / COUNT(DELIVERED)` (promised: 10 min day / 15 min night)
- **Night repeat rate (Q8):** `COUNT(customers with >= 2 delivered night orders since launch) / COUNT(customers with >= 1 delivered night order since launch)`
- **Refund rate by value (Q9):** `SUM(|refund_gmv| on DELIVERED) / SUM(gmv on DELIVERED)`
- **Refund rate by count:** `COUNT(has_refund on DELIVERED) / COUNT(DELIVERED)`
- **Conversion (RCT, no session data):** `COUNT(assigned customers with >= 1 delivered order in post-launch) / COUNT(assigned customers)`
- **Night orders / assigned user (Q12):** `COUNT(delivered night orders since launch in group) / COUNT(assigned customers in group)`
- **Per-order CM on filtered zero-delivery store-night:** `NULL / NaN` (undefined — never `0`).
- **Forecast joint block-bootstrap PI (Bonus 2):** `4,000` draws of circular 7-day 4-city residual vectors (`28` overlapping blocks), preserving empirical cross-city error correlation and within-week autocorrelation.
- **Risk-set matched DiD (Bonus 1):** Each adoption cohort (`Launch W1–W4`) compares adopters to customers with **zero** night orders on or before the end of that week across identical calendar 28-day pre/post windows, stratified on `city × tenure_quartile × prior_28d_day_orders_bin`.
- **Store-level cancel / refund rates (Drill-down):** `Cancel % = cancelled_orders / placed_orders`; `Ref cnt % = refunded_orders / delivered_orders`; `Ref GMV % = (gross_gmv − net_gmv) / gross_gmv`.
