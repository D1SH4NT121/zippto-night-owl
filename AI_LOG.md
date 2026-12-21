# AI Log — Zippto Night Owl

Real record of actions taken, checks performed, and genuine mistakes caught. Nothing fabricated.

## Phase 1: Data Quality & Cleaning (2026-12-21)

### What was done
- Created the project folder structure (`data/raw`, `data/processed`, `data/app`, `src`, `sql`, `notebooks`, `app`, `report`, `tests`) and `.gitignore` (keeping `data/raw/`, `data/processed/`, and secrets out of git).
- Extracted the uploaded `zippto_night_owl_v1.zip` into `data/raw/` (7 files: `orders.csv`, `customers.csv`, `experiment_assignment.csv`, `stores.csv`, `riders.csv`, `cost_sheet.json`, `cost_rider_by_hour.csv`). Added `src/download.py` to support clean-clone downloads from the GitHub release URL.
- Audited all 7 raw files using `src/audit_raw.py`, `src/audit_mysteries.py`, and `src/audit_mysteries2.py` before writing any cleaning rules.
- Built the deterministic cleaning pipeline in `src/clean.py` (`SEED = 42`), outputting cleaned Parquet tables to `data/processed/`, `data/processed/phase1_cleaning_log.csv`, `data/processed/phase1_extra_checks.json`, and `report/phase1_data_quality.md`.
- Added 7 assertion tests in `tests/test_clean.py` and verified all 7 pass.

### How it was checked
- Verified column schemas, null/blank patterns, exact and partial duplicates, timestamp formats, timezone offsets, city spellings, test-row flags, refund parent-child linkage, foreign keys, cross-table city agreement, promo formula exactness, delivery fee rules, calendar completeness, and zero-order store-nights.
- Confirmed cross-source duplicate pairs agree on every business column (including IST timestamp to 0 seconds and canonical city) before deduplicating.
- Confirmed all 3 raw-look "anomalies" from the prompt are artifacts of inspecting uncleaned data:
  1. Pre-launch and `night_enabled=False` orders in `00:00–04:00` were `legacy_pos` UTC rows actually belonging to `06:00–09:59 IST` (0 remain after UTC→IST conversion).
  2. `₹0` delivery fees in `control` were refund (`-R`) rows (0 remain among real orders; all 14,145 control night orders paid `₹25`, all 16,451 free-delivery night orders paid `₹0`).
  3. The `2026-11-23` spill consists solely of 36 refund (`-R`) rows created exactly `+6.0h` after parent orders placed on `2026-11-22`.
- Confirmed `phase1_cleaning_log.csv` row counts chain continuously from `340,249` raw rows down to `325,642` clean real orders, and GMV reconciles exactly to paise (`₹184,475,817.77` gross − `₹3,374,553.45` refunds = `₹181,101,264.32` net).

### Real mistakes found & fixed
1. **Initial prompt (written with AI) misattributed night orders before launch and at non-night stores**: The prompt stated *"Night delivery appears to launch on 2026-09-28, but some orders fall in 00:00–04:00 before that, and some are at stores with `night_enabled = False`."* Checking with code showed **both** causes of false night rows:
   - **Refund rows (`-R`)**: `2,946` refund rows fall in `00:00–04:00 IST` (because every refund is logged exactly `+6.0h` after its parent order, so evening orders placed 18:00–21:59 IST create refund rows after midnight): `1,461` pre-launch (`619` at `night_enabled=False`, `842` at `night_enabled=True`) plus `632` post-launch at `night_enabled=False` and `853` post-launch at `night_enabled=True`.
   - **Raw UTC timestamps (`legacy_pos`)**: Before UTC→IST conversion, `6,901` unique real morning orders (`06:00–09:59 IST`) appeared in `00:00–03:59 UTC` (`3,497` pre-launch and `3,008` at `night_enabled=False` stores).
   - After separating refund rows and converting UTC→IST, **0** real orders fall in `00:00–04:00 IST` before `2026-09-28` or at `night_enabled=False` stores.
2. **Silent failure in PowerShell `Expand-Archive`**: Inside the sandbox, `Expand-Archive` threw a `Write-Progress` `Access is denied` exception and extracted zero files. Caught immediately by checking `Get-ChildItem data\raw` and reading `cost_sheet.json`; fixed by extracting with Python's `zipfile` module and confirming all 7 files and sizes.
3. **Assumed wrong timestamp column name in first audit script (`audit_raw_part1.py`)**: Guessed `order_ts` instead of inspecting first, causing an `IndexError` when looking for time-like columns because the column is named `created_at` (and source is `source_system`, GMV is `gmv`). Fixed by reading actual schema output and writing `src/audit_raw.py` against exact column names.
4. **Merge suffix collision in `audit_mysteries.py`**: Created a column named `gmv_ref` before merging with `suffixes=("_ref", "_par")`, triggering `MergeError: duplicate columns {'gmv_ref'}`. Fixed in `src/audit_mysteries2.py` by selecting and renaming cleanly before merging.
5. **Pre-dedup vs post-dedup diagnostic count in `phase1_extra_checks.json`**: `legacy_pos_raw_00_04_utc_real_orders` was counted in Step 3 before removing duplicate `order_id`s (`7,020`), whereas the post-dedup count in `audit_mysteries.py` is `6,901`. Documented here so we only quote the right denominator (`6,901` unique real orders, `7,020` pre-dedup rows).

## Phase 2: Unit Economics (2026-12-21)

### What was done
- Installed `duckdb`, `statsmodels`, `streamlit`, `plotly`, and `reportlab` (approved by user).
- Defined canonical **GMV** once for the report and dashboard: **excludes `CANCELLED` orders**; **Gross GMV** = `₹179,631,206.20` (`316,981` delivered orders); **Net GMV** = `₹176,256,652.75` (net of `₹-3,374,553.45` refunds); memo excluded cancelled value = `₹4,844,611.57` (`8,661` orders).
- Rebuilt `src/metrics.py` using the user-approved primary rules:
  - **Cancelled**: `₹0` revenue, `₹0` rider cost, `₹0` packaging cost.
  - **Refunded**: `net_revenue = 22% × (GMV − discount − |refund|) + delivery_fee`; rider and packaging still apply.
  - **Night store cost**: `₹2,300 × 16 × 56 = ₹2,060,800.00` (including zero-order nights in the total; `0` occurred), spread evenly over each store-night's **delivered** orders.
- Defined 5 hour bands aligned with both dayparts and rider-cost tiers: `Night (00-04)` (₹58), `Morning (06-11)` (₹34), `Midday (11-17)` (₹34), `Evening (17-22)` (₹34), `Late Evening (22-00)` (₹42). Hours `04–06` IST are closed (0 orders).
- Computed sensitivities specifically requested: (1) cancelled orders still incurring rider + packaging cost, (2) full refund amount lost instead of 22% margin, (1+2) both combined, plus reference rows (pro-rata discount, ignore refunds).
- Updated `sql/phase2_unit_economics.sql` and `tests/test_metrics.py` (including live DuckDB SQL verification against pandas outputs).

### How it was checked
- Verified `night_store_cost_applied` sums to exactly `₹2,060,800.00` total and `₹2,300.00` on every one of the `896` store-nights (`0.0` on day orders).
- Verified canonical GMV excludes cancelled orders (`0.0` on cancelled rows) and Gross/Net GMV match `orders_clean.parquet`.
- Verified DuckDB SQL query outputs match Python/pandas CSV outputs within `< ₹0.02`.
- Confirmed directional robustness: across all 6 sensitivity scenarios, night CM is **positive before fixed store cost** and **negative after fixed store cost**.

### Real mistakes found & fixed
- **First Phase 2 draft used a different primary rule before confirmation**: Initially ran Phase 2 with cancelled-incurs-cost and pro-rata-discount refund adjustment before receiving the user's explicit primary rule choice (cancelled=0 cost, refund=22% of `(GMV - discount - |refund|)`, fixed cost spread over delivered orders, canonical GMV excluding cancelled). Rebuilt `src/metrics.py`, `sql/phase2_unit_economics.sql`, and `tests/test_metrics.py` cleanly to match the approved specification.
- **Semicolon inside SQL comment broke naive statement splitting in `tests/test_metrics.py`**: `sql/phase2_unit_economics.sql` had `;` inside a `--` comment line, causing DuckDB to fail on `rider + pkg still apply`. Removed the semicolon from the comment and stripped `--` comment lines before splitting statements in the test.

## Phase 4: Experiment Readout & Night Launch DiD (2026-12-21)

*(Phase 3 skipped temporarily because `questions.md` is not yet available; will complete Phase 3 before finalizing dashboard and report.)*

### What was done
- Added the full **Hour Band × City** margin table to `report/phase2_unit_economics.md` via `src/metrics.py` and re-verified all 5 Phase 2 tests pass.
- Built `src/experiment.py` (`SEED = 42`, `N_BOOT = 2000`) keeping **two separate causal questions**:
  1. **Fee waiver experiment** (`control` ₹25 vs `free_delivery` ₹0 at night only), analysed at the **customer level** (`N = 42,000`, including zero-order customers: `4,420` overall, `5,648` day, `33,032` night).
  2. **Night delivery launch** (non-randomised store rollout: `16` night-enabled vs `12` day-only stores), analysed via **Difference-in-Differences** (W1–W8 vs W9–W16, store-clustered SEs + TWFE check + pre-launch parallel-trends test).
- Ran SRM chi-square, city balance chi-square, tenure & pre-period balance (SMD + p-values), Welch t-tests, CUPED adjustments, delta-method + 2,000-rep customer bootstrap CIs for ratio metrics, Benjamini–Hochberg FDR & Bonferroni multiple-testing corrections, weekly novelty trend tests (WLS + customer-clustered OLS), and city subgroup checks.
- Saved DuckDB verification SQL to `sql/phase4_experiment.sql`, tests to `tests/test_experiment.py`, and markdown output to `report/phase4_experiment.md`.

### How it was checked
- Verified customer panel reconciles exactly to `orders_with_economics.parquet` (`post_launch` delivered orders, night/day/overall CM pre fixed).
- Verified both fixed-cost allocations (`assigned share` = `₹49.07/cust` and `order alloc`) sum to exactly `₹2,060,800.00`, and confirmed `assigned share` cancels identically in `T − C`.
- Verified DuckDB SQL queries in `sql/phase4_experiment.sql` match Python outputs.
- Verified DiD 2×2 identity equals both store-clustered OLS and two-way fixed-effects (`C(store_id) + C(order_date_ist)`) estimates.
- Verified delta-method 95% CIs against 2,000-rep customer-bootstrap 95% CIs for all 6 ratio metrics.

### Real mistakes found & fixed
- **Caught hardcoded illustrative numbers before running `src/experiment.py`**: An explanatory line in the markdown template initially had placeholder numbers for order-allocated rent per customer (`₹52.40` vs `₹45.70`). Caught before running and replaced with dynamic values computed directly from `cust["post_night_night_cost_ord_alloc"]`.
- **Two subtle statistical cautions kept explicit**:
  1. Pre-period conversion (`p = 0.0017`, `+1.05 pp`, `SMD = +0.0306`) and tenure (`p = 0.0088`, `-2.95 days`, `SMD = -0.0255`) are statistically detectable due to `N = 42,000` despite tiny SMDs (`< 0.04`). CUPED reduces variance on `overall` (`28.1%`) and `day` (`30.0%`) CM, and the night CM loss (`-₹12.73/cust`) survives Bonferroni (`p < 0.0001`).
  2. The `Day (06-00)` CM lift (`+₹6.40/cust`, `p = 0.0120`, `q_BH = 0.0300`) does **not** survive Bonferroni (`p = 0.1797`) and daytime order frequency is not significant (`p = 0.1119`), so we report it cautiously rather than claiming free delivery causally grew daytime demand.
  3. **ERROR CAUGHT (by user) — False claim that Mumbai breaks even at ₹25**: In Phase 2's earlier `phase2_city_breakeven.csv`, we multiplied *actual blended night volume* (which includes ~50% `free_delivery` orders boosted by the ₹0 fee waiver!) by the ₹25-fee margin. That falsely showed Mumbai at `+₹11,932.13` (above break-even). Fixed by adding `phase2_city_breakeven_control_scaled.csv`, scaling **control-only** night delivered orders per assigned customer to all assigned customers in each city:
     - **All 8 wks (W1–W8 post)**: Bengaluru `+₹46,640.40` (42.64 vs 39.1 BE → breaks even), **Mumbai `-₹30,530.25`** (36.70 vs 39.0 BE → **does NOT break even**), Hyderabad `-₹221,347.21`, Gurugram `-₹240,784.30`, All 4 cities `-₹446,021.36`.
     - **Steady state (W5–W8 post)**: Bengaluru `+₹18,841.47` (42.80 vs 39.9 BE → breaks even), **Mumbai `-₹3,876.37`** (37.30 vs 37.9 BE → **just shy, does NOT break even**), Hyderabad `-₹108,245.51`, Gurugram `-₹119,953.75`, All 4 cities `-₹213,234.16`.
  4. **Updated Phase 4 report** to include a dedicated **Conversion Summary Table (Night, Day & Overall)** right above the full effects table for quick reference.

## Phase 5: Streamlit Dashboard (2026-12-21)

### What was done
- Built `src/build_app_data.py` to generate compact committed files in `data/app/` (**`1.36 MB` total**), including `cube_orders.parquet` (week × city × store × hour_band × hour × experiment_group), `cust_repeat_cube.parquet` (exact repeat rate under any filter combination), and Phase 1/2/4 summary CSV/JSON files.
- Built shared KPI calculation module `src/dashboard_metrics.py` used by both `app/streamlit_app.py` and `tests/test_dashboard.py`.
- Built `app/streamlit_app.py` with:
  - Filters: City, Hour Band, Week (explicitly labeling `Pre` vs `Post`), and Experiment Group.
  - Pre-experiment warning banner when only W1–W8 are selected; friendly empty-selection fallback when 0 orders match.
  - Expandable on-screen definitions for every metric (canonical GMV excluding cancelled, Gross vs Net GMV, Repeat Rate, On-Time %, CM pre/post fixed cost).
  - 4 tabs: Overview & Trends, Interactive Drill-Down (`City → Store → Hour`), Unit Economics & Break-Even (incl. corrected control-scaled city break-even & sensitivity), and Experiment & DiD Readout (incl. Conversion summary & novelty decay chart).
- Added 5 assertion tests in `tests/test_dashboard.py` and smoke-tested live rendering via `streamlit.testing.v1.AppTest`.

### How it was checked
- Verified unfiltered dashboard totals match `phase2_summary.json` and `orders_with_economics.parquet` to exact paise (`316,981` delivered orders, `₹179,631,206.20` Gross GMV, `₹176,256,652.75` Net GMV, `₹2,060,800.00` night store cost, exact Repeat Rate `93.25%` and On-Time % `67.82%`).
- Verified filtered slices (night + control; empty night + W1–W4) match raw Parquet queries and return safe empty output.
- Verified `data/app/phase2_city_breakeven_control_scaled.csv` matches `data/processed/` identically (Bengaluru breaks even, Mumbai does not).
- Verified `AppTest` renders with `0` exceptions.

### Real mistakes found & fixed
- **Deprecated Streamlit parameter (`use_container_width=True`)**: `AppTest` on Streamlit `1.68.0` flagged `use_container_width` as deprecated (removed after `2025-12-31`). Replaced all occurrences with `width="stretch"`.

## Phase 6 (Draft): Report PDF & One-Page CFO Memo (2026-12-21)

### What was done
- Built `src/challenge_check.py` to stress-test the user's recommendation with reproducible repo code:
  - City-level Sens 1 (cancelled cost) & Sens 2 (full refund lost) at ₹25 (W5–W8 control-scaled) → `phase6_city_sensitivity_rs25.csv`.
  - Hub consolidation model (4 → 2 or 1 hub stores in Gurugram & Hyderabad at 100%/85%/70% retention) → `phase6_hub_consolidation.csv`.
  - Exact break-even delivery fee by city at steady-state volume → `phase6_city_breakeven_fee.csv`.
  - Store-level control-scaled W1–W8 check → `phase6_store_control_scaled.csv`.
- Built `src/build_report.py` generating 3 publication charts (`report/figures/fig1_hour_band_cm.png`, `fig2_novelty_and_did.png`, `fig3_city_breakeven_rs25.png`) and **`report/report.pdf`** (**5 balanced pages**, `315.8 KB`):
  - **Page 1**: Exact one-page Executive CFO Memo (decision, 3 numbered evidence points, city table, recommendation stress-test, risks, what would change the decision, explicit note that the city split is an observed projection rather than separate city-level experiments).
  - **Page 2**: Phase 1 data quality table + Phase 2 canonical GMV, margin build-up, Fig 1, hour-band table, sensitivity table.
  - **Page 3**: Full Hour Band × City margin table + Fig 3 + fee break-even + corrected control-scaled city break-even + **clearly marked Phase 3 placeholder (`PENDING questions.md`, zero invented questions)**.
  - **Page 4**: Phase 4 experiment readout (Fig 2 novelty + DiD, balance, CUPED + delta/bootstrap effects, store DiD, parallel trends).
  - **Page 5**: Recommendation stress-test (hub consolidation + city sensitivity at ₹25), limitations, and AI judgment table built from `AI_LOG.md`.

### How it was checked
- Visually inspected **all 5 rendered pages** of `report/report.pdf` via PDF page-image read (`read_file`).
- Confirmed zero invented numbers (every metric pulled directly from `data/processed/` CSV/JSON outputs).
- Confirmed exact page count = `5` and Page 1 holds the complete CFO Memo without spillover.

### Real mistakes found & fixed
1. **ReportLab built-in `Helvetica` lacks Unicode `₹` glyph**: Caught before running; switched entire PDF (styles, tables, footer) to matplotlib's bundled `DejaVuSans` TTF family (`₹`, `−`, `χ`, `²`, `≥`, `→`, `⚠` verified present via `fontTools`).
2. **Chart legend overlap & awkward pagination on first PDF render (8 pages)**: Visual inspection revealed `fig3` legend overlapped the Hyderabad `37.4` label, `Fee Scenario` table header spacing was tight, and 2–3 rows spilled onto extra half-blank pages (8 pages total). Raised `fig3` legend above plot (`ncol=2`), widened header column, shortened draft title tag, and tightened table padding → **5 crisp, zero-overlap pages**.
3. **PowerShell inline f-string parsing error** during initial one-liner stress test: moved all challenge calculations into reproducible script `src/challenge_check.py`.

## Dataset Link Verification & Dashboard Sync (2026-12-21)

### What was done
- Downloaded the updated CloudFront link (`1797832533988-zippto_night_owl_v1.zip`, `8,810,856` bytes) into a separate folder `data/raw_new/` without touching `data/raw/`. Verified all 7 files are **100% byte-for-byte identical** (matching names, sizes, row counts, columns, and SHA-256 checksums); neither `items`, `promos`, nor `questions.md` is present. Deleted `data/raw_new/` afterward.
- Updated `src/build_report.py` limitations to state explicitly that the brief mentions `items` and `promos` tables, but neither dataset link includes them. Rebuilt `report/report.pdf` (`316.0 KB`, `5` pages).
- Updated `src/build_app_data.py` to copy all 17 shared summary files into `data/app/` (**`1.37 MB` total**) so the Streamlit app and PDF report read the **exact same source files**.
- Updated `app/streamlit_app.py` to **6 tabs**: added **📋 CFO Memo**, **🧹 Data Quality & 12 Questions** (with `phase1_cleaning_log.csv` and a clearly marked `PENDING questions.md` section), and **SRM & Balance Checks** inside the **Experiment & DiD Readout** tab.
- Added `test_shared_pdf_and_app_source_files_identical()` to `tests/test_dashboard.py` checking byte-for-byte equality across all 17 shared source files between `data/processed/` and `data/app/`.

### How it was checked
- Verified `data/raw_new/` deleted (`Test-Path` = `False`).
- Ran all 4 test suites (`test_clean.py`, `test_metrics.py`, `test_experiment.py`, `test_dashboard.py`) — all **23 tests pass** — and confirmed `AppTest` renders all 6 tabs with `0` exceptions.

### Real mistakes found & fixed
- **Caught hardcoded subtraction in draft Data Quality KPI tile (`dq4`)**: Before running, noticed `Test Rows Quarantined` used `- 1133 - 2569`; replaced immediately with dynamic lookup from `phase1_cleaning_log.csv` Step 5 (`rows_affected`).

## Phase 3: v1.1 Dataset & The 12 Business Questions (2026-12-21)

### What was done
- Verified uploaded `zippto_night_owl_v1.1.zip` against `data/raw/`: all **7 data files are 100% byte-for-byte identical** (matching SHA-256). Added `questions.md` to the repo root and updated `src/download.py` to point `DATA_URL` to `https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797833337810-zippto_night_owl_v1.1.zip`.
- Created **12 dedicated DuckDB `.sql` files** (`sql/q01_delivered_orders.sql` … `sql/q12_experiment_night_orders.sql`) strictly matching `questions.md` definitions (**delivered orders only**, **since launch = ≥ 2026-09-28 00:00 IST**, **night = 00:00–04:00 IST**; Q10–Q11 query raw `orders.csv` directly).
- Built `src/run_questions.py` executing all 12 SQL files live in DuckDB and outputting `phase3_answers.csv`, `phase3_answers.json`, and `report/phase3_questions.md`.
- Added 3 verification tests in `tests/test_questions.py` cross-checking DuckDB answers against pandas.
- Updated `src/build_app_data.py`, `src/build_report.py`, `app/streamlit_app.py`, and `tests/test_dashboard.py`:
  - Synced `phase3_answers.csv` into `data/app/` (**18 shared source files**, `1.38 MB` total).
  - Removed all pending placeholders, draft tags, and the outdated missing `items`/`promos` limitation from both PDF and Streamlit.
  - Added full **12-question answer table (Page 4)** and **verbatim DuckDB SQL grid (Page 5)** to `report/report.pdf` (**7 pages** total, exact 1-page CFO memo on Page 1), plus interactive table & expandable SQL viewer in Streamlit.

### How it was checked
- Verified SHA-256 hashes of all 7 v1.1 data files match `data/raw/`.
- Executed all 12 `.sql` files live in DuckDB and cross-checked against pandas in `tests/test_questions.py`.
- Visually inspected Pages 1, 4, 5, and 7 of `report/report.pdf` (exact 7 pages, zero overlap, all Unicode glyphs crisp).
- Ran all 5 test suites (`test_clean`, `test_metrics`, `test_questions`, `test_experiment`, `test_dashboard`) and Streamlit `AppTest` smoke test.

### Real mistakes found & fixed
1. **Wrong prose interpretation on Q8 (`85.72%`)**: Draft one-liner in `src/run_questions.py` initially said *"Almost 3 in 4"* (`~75%`) before checking the DuckDB output (`85.72%`, `7,687 / 8,968`). Fixed immediately to *"More than 5 in 6 customers who try night delivery reorder at night within 8 weeks."*
2. **PDF pagination overflow on Page 4 (8 pages)**: First rebuild put Q9–Q12 SQL onto an extra page. Separated the 12-row answer table onto a clean **Page 4** and all 12 SQL queries into a readable 2-column grid on **Page 5** (tightening SQL font to `4.6pt`) → **7 balanced pages**.

## CFO Dashboard Redesign & Memo Alignment (2026-12-21)

### What was done
- Added `.streamlit/config.toml` with a single unified light theme (`base = "light"`, navy/teal/slate palette) and removed custom white-on-widget CSS overrides so all text stays crisp and readable regardless of OS dark mode.
- Added Indian number formatting helpers (`fmt_indian_num`, `fmt_inr`) in `src/dashboard_metrics.py` (no calculations changed).
- Redesigned `app/streamlit_app.py` for CFO review:
  - High-contrast KPI cards (clear uppercase label, bold large value, small grey note, **zero delta arrows**).
  - Removed all emojis and developer notes (`data/app`, `"numbers cannot drift"`, `"Pushback"`, raw filenames outside collapsed expanders).
  - **Empty filters = "All"** (`All cities`, `All hour bands`, `All 16 weeks`, `All groups`) and collapsed metric definitions.
  - **CFO Memo tab**: 3-line decision summary → 3 evidence cards (one headline number + one chart each) → Indian-formatted City Snapshot table → Key Risks & What Would Change This Decision → collapsed technical expander.
  - Plain English throughout (replacing bare `"Sens 1/2"`, `"SUTVA"`, `"DiD"`, `"CUPED"` with plain-English explanations and keeping technical details in collapsed expanders).
  - Clarified refund rate **both by order count and by value**: Night **`4.62%`** by order count (`1,357 / 29,343`) vs **`2.72%`** by GMV value (Question 9); Day **`2.99%`** by order count (`4,320 / 1,44,383`) vs **`1.81%`** by GMV value.
  - Rendered the 12-question table as a wrapped, Indian-formatted HTML table so no text is truncated.
- Updated Page 1 of `report/report.pdf` (`src/build_report.py`) to match the CFO Memo in plain English, Indian currency formatting, and exact refund-rate wording while remaining **exactly 1 page** (`7` pages total).
- Added `test_indian_currency_formatting_and_clean_copy()` in `tests/test_dashboard.py`.

### How it was checked
- Ran all 5 test suites (`27 / 27` tests passed) + Streamlit `AppTest` (`0` exceptions, `6` tabs).
- Captured and visually inspected real live-rendered screenshots via headless Chrome DevTools Protocol (`CFO Memo` top + lower, `Overview & Trends`, `Data Quality & 12 Questions`).
- Visually inspected Page 1 of `report/report.pdf` (exact 1 page, clean Unicode glyphs, Indian formatting).

### Real mistakes found & fixed
1. **Browser subagent could not attach to Chrome**: Remote debugging wasn't enabled in the user's open Chrome (`DevToolsActivePort ENOENT`). Captured real rendered screenshots via a temporary headless Chrome CDP script in scratch instead, inspected them, and stopped the temporary Streamlit server afterward.
2. **Visual catches spotted directly on screenshots**:
   - First screenshot showed Row 2 KPI card (`NIGHT STORE FIXED COST`) wrapped its subtitle to 2 lines and evidence card 3 wrapped to 3 lines → shortened subtitle and added matching `min-height` so all cards and charts align on identical horizontal baselines.
   - `Delivered Orders by Week` annotation `"Night launch"` touched the Week 9 bar → raised `yaxis_range` and placed annotation cleanly at `top`.
   - `st.dataframe` on the 12-question table clipped Q2's answer and Takeaways at 10 rows tall → replaced with a clean wrapped HTML table displaying all 12 rows in Indian rupee formatting.

## Bento Fintech Dashboard Redesign (2026-12-21)

### What was done
- Redesigned the Streamlit dashboard in the Bento fintech style matching the uploaded reference screenshots — **zero calculations, numbers, or recommendations changed**:
  - `app/styles.css` — single simply-commented stylesheet (`#F2F2F3` page, `#FAFAFA` cards with `20px` corners and soft shadow, `Geist`/`Inter` typography, `#1663F6 → #2318C7`, `#16A34A`, `#F72585`, red `#DC2626` strictly for losses, hidden default Streamlit header/footer/sidebar, responsive `@media (max-width: 960px)` stacking).
  - `app/components.py` — reusable card and chart helper functions (`brand_lockup`, `page_header`, `card_header`, `small_kpi_card`, `city_progress_card`, `night_waterfall_chart`, `pink_stepped_lift_chart`, `hour_dot_chart`, `insight_card_html`, `note_rows_card`, `clean_html_table`).
  - `app/streamlit_app.py` — top brand + dark-pill navigation (`Overview`, `Decision`, `Drill-down`, `Economics`, `Experiment`, `Data & Questions`), single compact filter row replacing the sidebar (empty = All, week range slider `W1–W16`), Bento `Overview` grid (striped-blue night margin waterfall, Gross GMV with striped city bars, pink stepped lift chart, green hour dot-matrix chart, gradient insight card linking to `Decision`, and 4 filtered KPI cards), clean `Decision` page (3 decision lines, 3 evidence cards, Bengaluru refund-loss dependency statement, risks & triggers as short rows), and moved hub consolidation table + technical notes to `Economics`.
  - Added `night_waterfall.csv` export inside `src/build_app_data.py` (`data/app/` = `1.38 MB`).
  - Updated `tests/test_dashboard.py` to compile `app/components.py`, check `app/styles.css` and `night_waterfall.csv`, and verify waterfall subtotal/final match `phase2_by_day_night.csv`.

### How it was checked
- Ran all 5 test suites (`27 / 27` passed) + Streamlit `AppTest` (`0` exceptions, `7` working buttons: `6` nav pills + `1` `Read Decision` CTA).
- Captured live rendered screenshots via headless Chrome CDP for **all 6 pages at `1366px`** plus **`Overview` at `760px` narrow width**, visually inspected every screenshot, and stopped the temporary Streamlit server afterward.

### Real mistakes found & fixed (all caught on screenshots!)
1. **Washed-out waterfall bars**: Initial Plotly `marker.pattern` used `rgba` white `fgcolor` + `solidity=0.62`, which painted bars nearly solid white, and separate `go.Bar` traces defaulted to `barmode="group"`. Fixed using solid hex stripe colors, `solidity=0.34`, and `barmode="overlay"`.
2. **Streamlit didn't reload imported `app/components.py`**: Hot-reload watched only `app/streamlit_app.py`, leaving the old faint waterfall visible until restarting the server cleanly. Verified vivid royal-blue, indigo, and red striped bars after restart.
3. **Faint `"Read Decision"` button text**: Default Streamlit button styling washed out white text over a pale translucent fill; switched to vivid blue-indigo gradient pill with crisp white text.
4. **Oversized `h3` card titles & narrow-screen mid-word wraps**: Added `!important` on `18px` card titles and added responsive flex-wrap rules at `<= 960px` so narrow screens stack into clean 2-column cards with zero mid-word breaks.
5. **Tight `"Launch"` annotation on Experiment store chart**: Moved annotation to `bottom right` and lifted legend slightly (`y=1.14`) so labels never collide.

## Logo Upgrade & Two Reference-Style Cards (2026-12-21)

### What was done
- Replaced only the brand logo lockup with a bespoke rounded owl-and-crescent emblem (`app/assets/zippto_logo.png`) and two-weight wordmark (`Zippto Night Owl`).
- Updated **only two cards** using the reference image's style (zero calculation or other dashboard changes):
  1. **`Gross GMV by city` (Overview)**: Replaced striped progress bars with a pure-SVG semicircle arc chart (`250°` sweep, thick rounded caps with clean gaps, total `₹17.96 Cr` centred, right-side dotted-leader legend in crores, white inner card, follows all filters).
  2. **`Fee test trend` (Experiment)**: Replaced the left card with a straight-line chart (no smoothing) comparing weekly night delivered orders per assigned customer for **Free delivery** (blue) and **Paid ₹25** (green), W1–W8 after launch — separated end pills (`Free delivery` / `Paid ₹25`), week selector (`default W8`), dashed vertical marker with triangles, compact dark 2-line tooltip (`Free`, `Paid`, lift `%`), white inner card, and explicit note stating which filters apply (fixed to all 42,000 assigned customers, night hours, W1–W8 after launch).

### How it was checked
- Ran all 5 test suites (`27 / 27` passed) plus `AppTest` edge cases: empty filter (`Night` in `W1–W4`), single-city filter (`Bengaluru`), and switching `Fee test trend` week selector to `W1` (`0` exceptions).
- Captured live screenshots via headless Chrome CDP at both `1366px` and narrow `760px`, visually inspected all 4 views, and stopped the temporary Streamlit server afterward.

### Real mistakes found & fixed
- **Narrow-screen clipping on `Fee test trend` (`760px`)**: The first narrow screenshot clipped the right end of the `Free delivery` pill (`Free delive`) and overlapped the 1-line dark tooltip with the blue curve. Fixed by widening `xaxis` range slightly (`11.2`), switching the dark callout to a compact 2-line tooltip placed cleanly above both lines, and restarting the Streamlit server so updated `app/components.py` loaded cleanly.
- **Two analytical caveats kept explicit**:
  1. In `phase2_by_night_group.csv`, allocating fixed rent per delivered order assigns more total rent (`₹1,105,490.53` vs `₹955,309.47`) to `free_delivery` only because it has more orders; actual store rent is fixed regardless of group.
  2. In `phase2_city_breakeven.csv`, city totals at `₹25` vs `₹0` hold current volume fixed (no price-elasticity adjustment yet; causal lift is measured in Phase 4).

## Decision Gauges, Soft-Row City Table & Drill-Down City Selector Strip (2026-12-21)

### What was done
- Added **only three reference-styled UI updates** across `app/components.py`, `app/styles.css`, and `app/streamlit_app.py` (keeping current colours, `Geist`/`Inter` font, and all calculations, numbers, and recommendations unchanged; no truck/map/profile/icons/fake buttons):
  1. **Decision page — four city gauges** (`city_gauge_card` + `city_status_meta`): `"Engine Load"`-style semicircle gauges showing projected night orders per store-night at `₹25` vs each city's break-even with a dark tick marker at break-even, labelled `"Projected, weeks 5-8, fixed"`, with status pills beneath: Bengaluru `"Keep, check refunds"`, Mumbai `"4-week trial"`, Hyderabad & Gurugram `"Pause"`.
  2. **Decision page — soft-row City snapshot table** (`soft_orders_table`): Styled like the `"Orders"` table with soft floating rounded rows, keeping every original column (`City`, `Orders / store-night`, `Break-even`, `Gap`, `4-week profit`, `Break-even fee`, `If full refund lost`) and adding `Status` with the matching pills.
  3. **Drill-down page — clickable city selector cards**: Replaced the city dropdown with a 4-card selector strip showing city name, night orders, and margin per night order, highlighting the selected card with a blue border and respecting all active filters.

### How it was checked
- Ran all 5 test suites (`27 / 27` passed) plus `AppTest` edge-case checks (Decision load, Drill-down click to Mumbai, daytime-only filter with 0 night orders, empty filter `Night` + `W1–W4`).
- Captured and visually inspected live screenshots via headless Chrome CDP at `1366px` and `760px` (`01_decision_gauges_1366.png`, `02_decision_gauges_760.png`, `03_drilldown_cards_1366.png`, `04_drilldown_cards_760.png`) and stopped the temporary Streamlit server afterward.
- Note on narrow screens (`760px`): gauges and city selector cards wrap cleanly to 2×2 grids; the City snapshot table scrolls horizontally inside `.soft-table-wrap` so the rightmost columns (`If full refund lost`, `Status`) remain accessible without shrinking text.

## Thin Grey Card Borders, JetBrains Mono Numerals & Equal-Height Row Alignment (2026-12-21)

### What was done
- Applied **only three style changes** in `app/styles.css` plus a 1-line responsive wrapper (`st.container(key="econ_top")`) in `app/streamlit_app.py` (no layout, colour, chart, filter, text, calculation, or number changes; no dark mode, buttons, icons, or new cards):
  1. **Card borders & shadows**: Added thin `1px solid #D4D4D8` borders and soft shadows (`0 1px 4px rgba(15, 23, 42, 0.035), 0 1px 2px rgba(15, 23, 42, 0.02)`) across `.b-card`, `.gauge-card`, bordered chart containers (`div[data-testid="stLayoutWrapper"] > div[data-testid="stVerticalBlock"]`), `.decision-line`, and city selector buttons. Inner white chart boxes use subtle `1px solid #E4E4E7`.
  2. **Monospace numerals**: Loaded `JetBrains Mono` (fallback `'Cascadia Mono', 'Consolas', monospace`) strictly on large KPI values (`.big-num`, `.med-num`, `.insight-num`, `.arc-total`, `.gauge-val`) and numeric table body cells (`.clean-table td.num`, `.soft-table td.num`). Kept existing font everywhere else, including uppercase table headers (`th.num`). Verified `₹` renders crisply in `JetBrains Mono`.
  3. **Equal-height row alignment**: Stretched flex columns and cards in the same row to identical heights with consistent vertical spacing; also enabled smooth horizontal scroll on `.clean-table` at `<= 960px` and stacked the two wide Economics charts full-width at `<= 960px` so horizontal bar labels do not clip.

### How it was checked
- Ran all 5 test suites (`27 / 27` passed); re-ran `tests/test_dashboard.py` after the `econ_top` wrapper edit (`7 / 7` passed).
- Captured and inspected **12 live screenshots** (all 6 pages at `1366px` and `760px`) via headless Chrome CDP; confirmed `docOverflow=0`, `overflow=[]`, `JetBrains Mono:400`/`500` loaded, and **`diff: 0`** on every card row at `1366px`. Stopped the temporary Streamlit server afterward.

### Real mistakes found & fixed
1. **Streamlit `1.68.0` DOM wrapper change**: `st.container(border=True)` renders `div[data-testid="stLayoutWrapper"] > div[data-testid="stVerticalBlock"]` instead of `[data-testid="stVerticalBlockBorderWrapper"]`, which initially left bordered chart cards with Streamlit's default darker border and uneven heights (`Experiment` row differed by ~90px). Caught via DOM inspection and updated the selector so every card row snaps to `diff: 0`.
2. **Uppercase table headers inherited monospace**: Using `.clean-table .num` / `.soft-table .num` applied `JetBrains Mono` to `th.num` headers. Scoped monospace strictly to `td.num` so only numeric values use monospace.
3. **Narrow-screen clipping on Economics (`760px`)**: `Alternative accounting rules` clipped its long horizontal bar labels when squeezed into half width (`~355px`), and wide tables overflowed past card edges. Wrapped Economics top charts in `key="econ_top"` (stacking full-width at `<= 960px`) and added `overflow-x: auto` to `.clean-table` at `<= 960px`.

## Page Gradient & White Card Refresh (2026-12-21)

### What was done
- Updated **only** the page background and card/chart background colours (nothing else changed):
  - `app/styles.css`: Page canvas changed to a subtle fixed gradient `linear-gradient(135deg, #EEF6F1 0%, #F4F5F5 100%)` (top-left mint tint fading to `#F4F5F5`); `--bg-card`, `.gauge-card`, and `[class*="st-key-dd_city_"] button` changed from `#FAFAFA` to `#FFFFFF`.
  - `app/components.py` and `app/streamlit_app.py`: Updated all Plotly `paper_bgcolor` and `plot_bgcolor` values from `#FAFAFA` to `#FFFFFF` so charts blend seamlessly inside white cards.

### How it was checked
- Ran all 5 test suites (`27 / 27` passed).
- Captured and visually inspected all 6 pages at `1366px` via headless Chrome CDP; confirmed `card=rgb(255, 255, 255)`, `main=transparent`, `appGrad=True`, and `offWhitePlots=[]` across all 6 pages, with crisp text readability and zero leftover `#FAFAFA` chart boxes. Stopped the temporary Streamlit server afterward.

## Filter Persistence Audit, Control-by-Control Tests & 6 Targeted Design Fixes (2026-12-21)

### Root cause found & fixed
- **Filter state & fixed-page confusion**:
  1. None of the 4 top filter widgets (`City`, `Hour band`, `Week range`, `Night fee group`) had explicit `st.session_state` keys (`flt_cities`, `flt_bands`, `flt_weeks`, `flt_groups`), so unkeyed state could drop across remounts or disabled states.
  2. All 4 top filters stayed enabled and clickable on fixed pages (`Decision`, `Economics`, `Experiment`, `Data & Questions`), where changing them had zero effect.
  3. The header scope pill omitted `Night fee group`.
  - Fixed by assigning persistent `st.session_state` keys to all 4 filters, disabling them (with saved selections visible + a 1-line note explaining why) on the 4 fixed pages, adding `Night fee group` to the scope pill, and stating `"Fixed"` + **why** on the 3 fixed cards on `Overview`.
  - *(Honest note: On a clean Streamlit `1.68.0` run, selecting `Gurugram + Hyderabad`, `Morning + Late Evening`, and `W1–W12` on `Overview` already filtered to `19,569` delivered orders in both `AppTest` and headless Chrome, confirming the risk came from unkeyed state and active controls on fixed pages.)*

### Design fixes applied (strict scope)
1. `.streamlit/config.toml`: Changed `primaryColor` from `#0F766E` to `#1663F6` so filter tags and the week slider match the chart blue.
2. `app/styles.css`: Removed the inner border/background box from `.arc-inner` inside `Gross GMV by city`.
3. `app/styles.css`: Added `12px` spacing between the three `.decision-line` boxes on `Decision`.
4. `app/streamlit_app.py`: Replaced all 12 occurrences of `"rent"` with `"store cost"` (verified 0 remaining matches in `app/*.py` and `app/*.css`).
5. `app/components.py` + `app/streamlit_app.py`: Added `fmt_inr_short` and `apply_indian_rupee_ticks` so rupee chart axes use Indian lakh (`L`) / crore (`Cr`) labels instead of `k` or `M`.
6. `app/styles.css` + `app/streamlit_app.py`: Left-aligned Drill-down city selector card text and added a `16px` spacer between the store table and hourly charts.

### How it was checked
- Added `test_controls_and_persistence_in_app` to `tests/test_dashboard.py` (drives widgets inside `AppTest`, checks `19,569`, `Night fee group`, `SHYD00`, and `W1` against raw `orders_with_economics.parquet`, checks disabled filters + preservation across all 6 pages, checks no `"rent"` or `k`/`M` axis labels).
- All 5 test suites passed: **28 / 28**.
- Captured and inspected live screenshots across `Overview`, `Decision`, `Drill-down`, `Economics`, and `Experiment` (`01_overview_filtered.png` … `05_experiment_fixed.png`) and stopped the temporary Streamlit server afterward.
