# Zippto Night Owl — Late-Night Delivery & Free-Delivery Case Study

An end-to-end analytics project answering two separate business questions for Zippto:

1. **Should Zippto keep late-night delivery (00:00–04:00 IST)?**
2. **Should Zippto keep the free-delivery offer at night (₹0 vs ₹25 fee)?**

- **Live dashboard:** `[LIVE_DASHBOARD_URL — add Streamlit Community Cloud link after deploying]`
- **Full report & 1-page CFO memo:** [report/report.pdf](report/report.pdf)
- **Data download (`v1.1`):** https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797833337810-zippto_night_owl_v1.1.zip

> All analysis uses the cleaned 16-week dataset (**3 Aug – 22 Nov 2026 IST**, 8 weeks pre-launch and 8 weeks post-launch from **28 Sep 2026**) with fixed random seed `42`.

---

## Decision & Conditions

1. **End free night delivery immediately and charge ₹25** (consider testing ₹29–₹35 where feasible).
   - Free delivery cut night contribution margin by **−₹12.73 per assigned customer** (`p < 0.0001`), and its weekly order lift decayed from **+36.6%** in Week 1 to **−0.03%** in Week 8 (trend `p = 0.0018`).
2. **Keep night delivery in Bengaluru — conditional on refund loss.**
   - Projected at ₹25 using paying-group demand (Weeks 5–8 steady state), Bengaluru clears break-even (**42.80 vs 39.9** delivered orders/store-night, **+₹18,841/4 weeks**) under the primary rule, and stays positive if cancelled orders still incur rider and packaging costs (**+₹6,898/4 weeks**).
   - **Refund risk:** If Zippto absorbs **100% of refunded value** instead of only the 22% goods margin, Bengaluru flips negative (**−₹30,273/4 weeks**, needing 48.5 orders/store-night). Raise the fee to ₹30–₹35 or exit if full refund loss is confirmed.
3. **Run a 4-week trial in Mumbai at ₹25+.**
   - Mumbai sits just shy of break-even (**37.30 vs 37.9** orders/store-night, **−₹3,876/4 weeks**; exact break-even fee **₹25.93**). Keep it only if steady-state volume reaches **38+ delivered orders/store-night** at ₹25+ (**40+** if cancelled orders incur rider and packaging costs); otherwise exit.
4. **Pause night delivery in Gurugram and Hyderabad.**
   - At ₹25 steady-state paying-group demand, Hyderabad (**21.68 vs 37.4**, **−₹1,08,246/4 weeks**) and Gurugram (**21.13 vs 39.5**, **−₹1,19,954/4 weeks**) fall far below break-even.
   - Revisit only if a small 1–2 hub store pilot proves the 15-minute night delivery promise holds with **85–100% order retention**. (With 2 hubs per city at 100% retention, both turn positive — Hyderabad +₹20,565 and Gurugram +₹8,848 per 4 weeks — but both slip negative at 85% retention.)

*Scope note: Only the fee waiver was tested in a randomised experiment. The city-by-city plan is based on observed demand projected at ₹25, not separate city-level experiments.*

---

## Four Key Numbers

| Metric | Value | Source |
| --- | --- | --- |
| **Night margin after fixed store cost** | **−₹24.36 / order** (−₹7,14,893 total; +₹45.87 before ₹70.23 store cost) | `data/processed/phase2_summary.json` |
| **Free-delivery impact (all assigned customers)** | **−₹12.73 / customer** night margin (−₹2,68,558 treated arm); −₹6.32 all-hours | `data/processed/phase4_summary.json` |
| **Weekly free-delivery night order lift** | **+36.6%** (Week 1) → **−0.03%** (Week 8) | `data/processed/phase4_novelty_weekly.csv` |
| **Cities breaking even at ₹25 (Weeks 5–8)** | **1 of 4** (Bengaluru only; all 4 combined lose −₹2,13,234 / 4 weeks) | `data/processed/phase2_city_breakeven_control_scaled.csv` |

---

## Folder Structure

```text
.
├── .streamlit/config.toml        # Light theme and #1663F6 accent colour
├── app/
│   ├── assets/zippto_logo.png    # Brand icon
│   ├── components.py             # Reusable Bento cards, SVG charts & Plotly builders
│   ├── streamlit_app.py          # 6-page interactive Streamlit dashboard
│   └── styles.css                # Single stylesheet
├── data/
│   ├── app/                      # Committed compact files powering the dashboard (1.38 MB)
│   ├── processed/                # Gitignored intermediate cleaned & summary outputs
│   └── raw/                      # Gitignored downloaded raw CSV/JSON files
├── notebooks/                    # Reserved for exploratory notebooks
├── report/
│   ├── figures/                  # Charts embedded in the PDF report
│   ├── phase1_data_quality.md
│   ├── phase2_unit_economics.md
│   ├── phase3_questions.md
│   ├── phase4_experiment.md
│   └── report.pdf                # 7-page report with 1-page CFO memo on Page 1
├── sql/                          # DuckDB queries (phase2, phase4, and q01–q12)
├── src/
│   ├── download.py               # Downloads & extracts dataset v1.1 into data/raw/
│   ├── clean.py                  # Deterministic cleaning pipeline (seed = 42)
│   ├── metrics.py                # Unit economics, hour bands, sensitivities & break-even
│   ├── run_questions.py          # Runs q01–q12 SQL queries in DuckDB
│   ├── experiment.py             # Customer RCT, CUPED, bootstrap, novelty & store DiD
│   ├── challenge_check.py        # City sensitivity & hub consolidation stress-tests
│   ├── dashboard_metrics.py      # Shared KPI aggregation & Indian currency formatting
│   ├── build_app_data.py         # Builds data/app/ cube and copies shared summary files
│   ├── build_report.py           # Generates report/figures/ and report/report.pdf
│   └── audit_*.py                # Early one-off raw-data audit scripts
├── tests/
│   ├── test_clean.py             # 7 data quality assertions
│   ├── test_metrics.py           # 5 unit economics & DuckDB reconciliation tests
│   ├── test_questions.py         # 3 Q1–Q12 DuckDB vs pandas checks
│   ├── test_experiment.py        # 5 RCT, CUPED & DiD assertions
│   └── test_dashboard.py         # 8 dashboard, sync & in-app control tests
├── AI_LOG.md                     # Honest log of actions, checks & real mistakes caught
├── questions.md                  # The 12 official business questions from v1.1
├── requirements.txt              # Python dependencies
└── README.md
```

---

## How to Run

### 1. Install dependencies

```bash
python -m pip install -r requirements.txt
```

### 2. Rebuild the full pipeline from scratch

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

*(Note: `data/raw/` and `data/processed/` are gitignored. The dataset zip `v1.1` contains all 7 data files plus `questions.md`, already copied to the repo root.)*

### 3. Run all 28 verification tests

```bash
python tests/test_clean.py
python tests/test_metrics.py
python tests/test_questions.py
python tests/test_experiment.py
python tests/test_dashboard.py
```

### 4. Launch the dashboard locally

```bash
streamlit run app/streamlit_app.py
```

The dashboard reads only the committed `1.38 MB` files in `data/app/`, matching the PDF report's shared source files byte-for-byte.

---

## Data Summary & Key Definitions

- **Source:** Zippto Night Owl `v1.1` — 7 data files (`orders.csv`, `customers.csv`, `experiment_assignment.csv`, `stores.csv`, `riders.csv`, `cost_sheet.json`, `cost_rider_by_hour.csv`).
- **Cleaning:** `340,249` raw rows → **`325,642`** real orders (`316,981` delivered, `8,661` cancelled), `10,005` refund rows (`−₹33,74,553.45`), `900` unique test orders quarantined, and `3,702` duplicate rows removed (`1,133` exact + `2,569` partial/cross-source). `102,224` raw rows carried UTC timestamps (`Z`) and were converted to IST before assigning hour bands.
- **Canonical GMV:** Excludes cancelled orders (`₹48,44,611.57` excluded). **Gross GMV:** `₹17,96,31,206.20`; **Net GMV:** `₹17,62,56,652.75`.
- **Primary margin rules:**
  - `net_revenue = 22% × (GMV − discount − |refund|) + delivery_fee`
  - **Cancelled orders:** ₹0 revenue, ₹0 rider cost, ₹0 packaging cost.
  - **Refunded orders:** 22% goods margin lost on the refund; rider and packaging (₹7) still apply.
  - **Night store cost:** ₹2,300 × 16 night-enabled stores × 56 nights = **₹20,60,800** (zero empty store-nights), spread across delivered night orders.

---

## Assumptions & Limitations

- **City split is a projection, not separate experiments:** Assumes free-delivery customers order at the ₹25 paying-group rate in each city.
- **Refund-rule sensitivity:** By order count, **4.62%** of night orders receive a refund (`1,357 / 29,343`) vs **2.99%** daytime (`4,320 / 1,44,383`). By GMV value (Question 9), refunded value is **2.72%** at night vs **1.81%** daytime (most refunds are partial). If Zippto loses 100% of refunded value, Bengaluru flips negative at ₹25.
- **Shared riders & households (interference):** Both experiment arms share 240 riders and 16 night stores, and household members in opposite arms may share accounts.
- **Short festive window:** The 8 post-launch weeks fall in Oct–Nov and cannot measure long-term habit or churn.
- **Store launch comparison limits:** Night delivery rollout was not randomised (16 night-enabled vs 12 daytime-only stores), store count is small (28), and nearby daytime-only stores could experience spillover.
- **No session data:** Conversion is measured per assigned customer, not per app visit.
- **Boundary refund lag:** Refunds are logged exactly `+6.0h` after parent orders, so late orders on 22 Nov 2026 night could still receive refunds past the file cutoff (`2026-11-23`).
- **Missing distance data for hub pilot:** No store coordinates or delivery radius are in the dataset, so the 15-minute night SLA cannot be verified from data alone before consolidating hubs.
- **Note on Phase 4 wording:** `report/phase4_experiment.md` and `src/experiment.py` still use the phrase "fixed rent" / "allocated rent share" in two explanatory lines; all dashboard pages, `phase3_answers.csv`, and `report/report.pdf` use "store cost".

---

## How AI Was Used

AI assisted with writing scripts, DuckDB SQL queries, PDF generation, Streamlit UI styling, automated tests, and visual checks via headless Chrome screenshots. Every action, verification check, and real mistake caught is recorded in [AI_LOG.md](AI_LOG.md). Highlights:

- **Caught by code audit:** The initial AI-written prompt claimed night orders existed before launch and at non-night stores; auditing the raw data showed these were `2,946` refund (`-R`) rows logged `+6.0h` after evening orders and `6,901` unique `legacy_pos` morning orders stamped in UTC (`0` real night orders remain after cleaning).
- **Caught by user:** An earlier break-even table claimed Mumbai broke even at ₹25 by multiplying blended volume (including boosted `free_delivery` orders) by the ₹25 margin. It was replaced with the control-only scaled projection, showing Mumbai does not break even (−₹3,876 / 4 weeks).
- **Other AI errors caught & fixed during the build:** Silent PowerShell `Expand-Archive` failure (switched to Python `zipfile`), wrong initial column name (`order_ts` vs `created_at`), a merge suffix collision, a pre-dedup vs post-dedup UTC diagnostic count (`7,020` vs `6,901`), a semicolon inside a SQL comment breaking DuckDB test splitting, placeholder numbers caught before running `src/experiment.py`, a misstated Q8 prose summary (`85.72%` initially called "Almost 3 in 4", fixed to "More than 5 in 6"), deprecated `use_container_width=True`, and dashboard visual/DOM bugs spotted on live screenshots (washed-out waterfall bars, Streamlit `1.68.0` bordered-container wrapper change causing uneven row heights, monospace leaking onto table headers, narrow-screen clipping, unkeyed filter widgets, and active filters on fixed pages).
