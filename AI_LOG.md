# AI Log — Zippto Night Owl (Minor Development Notes)

Lightweight chronological log of minor debugging incidents, small syntax/tooling fixes, and UI/styling observations. All major project architecture, data-cleaning results, unit economics, SQL answers, experiment methodology, findings, dashboard features, report contents, and test coverage are documented in **[README.md](README.md)**.

*Transparency note:* As recorded in [README.md](README.md), AI (Antigravity and Claude) helped write most scripts, SQL, tests, dashboard code, and the PDF report; the project owner ran the project, confirmed Phase 2 primary rules, directed dashboard revisions, obtained `v1.1` (`questions.md`), caught the Mumbai break-even error, and pushed the repo.

---

## 2026-12-21 — Phase 1: Cleaning & Raw-Data Audit
- PowerShell `Expand-Archive` failed silently inside the sandbox (`Write-Progress: Access is denied`, 0 files extracted); caught by checking `data/raw/` and switched to Python `zipfile`.
- First draft audit script (`src/audit_raw_part1.py`) guessed `order_ts` instead of checking schema (`IndexError`); actual column names (`created_at`, `source_system`, `gmv`) were used in `src/audit_raw.py`.
- `src/audit_mysteries.py` hit a pandas `MergeError` from a pre-created `gmv_ref` column colliding with `suffixes=("_ref", "_par")`; cleaned up in `src/audit_mysteries2.py`.
- `phase1_extra_checks.json` recorded pre-dedup `legacy_pos_raw_00_04_utc_real_orders` (`7,020` rows), whereas post-dedup unique real orders in `audit_mysteries.py` is `6,901`; noted so the right denominator is quoted.

## 2026-12-21 — Phase 2: Unit Economics
- A semicolon inside a `--` SQL comment in `sql/phase2_unit_economics.sql` broke naive statement splitting in `tests/test_metrics.py`; removed the semicolon and stripped `--` lines before executing in DuckDB.

## 2026-12-21 — Phase 3: v1.1 & SQL Questions
- Draft Q8 takeaway prose in `src/run_questions.py` initially said *"Almost 3 in 4"* before checking DuckDB output (`7,687 / 8,968 = 85.72%`); fixed to *"More than 5 in 6"*.
- First PDF rebuild spilled Q9–Q12 SQL onto an 8th page; separated the 12-question table (Page 4) and 2-column SQL grid (Page 5, `4.6pt` font) back to 7 pages.

## 2026-12-21 — Phase 4: Experiment Readout
- Draft markdown template for `src/experiment.py` had literal values (`₹52.40` vs `₹45.70`) written before running; replaced with dynamic f-strings computed from `cust["post_night_night_cost_ord_alloc"]`. *(These matched the real computed means.)*

## 2026-12-21 — Phase 5: Dashboard Compatibility & Visual Fixes
- Replaced deprecated Streamlit parameter `use_container_width=True` with `width="stretch"` after `AppTest` warnings on Streamlit `1.68.0`.
- Browser subagent could not attach to open Chrome (`DevToolsActivePort ENOENT`); used a temporary headless Chrome CDP script in scratch for screenshot checks and stopped the preview server afterward.
- Initial waterfall `marker.pattern` used `rgba` white `fgcolor` + `solidity=0.62` and default `barmode="group"`, making bars look faint; switched to solid hex stripe colours, `solidity=0.34`, and `barmode="overlay"`.
- Streamlit hot-reload did not reload imported `app/components.py`, leaving stale waterfall/chart rendering until restarting the preview server.
- Default Streamlit styling washed out `"Read Decision"` button text; styled as a gradient pill with crisp white text.
- Shortened Row 2 KPI subtitle and matched `min-height` across evidence cards; moved `"Night launch"` annotation off Week 9 bar and adjusted `"Launch"` annotation to `bottom right` with legend `y=1.14`.
- Replaced `st.dataframe` on the 12-question view with a wrapped HTML table so Q2 answers and takeaways were not clipped.
- Widened `Fee test trend` `xaxis` range (`11.2`) and switched to a compact 2-line dark tooltip so the right end pill did not clip at `760px`.
- Added `!important` on `18px` card titles and `@media (max-width: 960px)` flex-wrap rules to prevent narrow-screen mid-word wraps.
- **Streamlit `1.68.0` DOM wrapper change:** `st.container(border=True)` renders `div[data-testid="stLayoutWrapper"] > div[data-testid="stVerticalBlock"]` instead of `[data-testid="stVerticalBlockBorderWrapper"]`, which initially left default dark borders and uneven card heights (`~90px` diff on `Experiment`); caught via DOM probe and fixed.
- Scoped `JetBrains Mono` strictly to `td.num` after noticing `.clean-table .num` / `.soft-table .num` applied monospace to uppercase `th.num` headers.
- Wrapped Economics top charts in `st.container(key="econ_top")` so wide horizontal bar labels stack full-width at `<= 960px` instead of clipping; added `overflow-x: auto` to `.clean-table` at `<= 960px`.
- Noted minor UI behaviour left untouched per strict no-layout-change scope: two long filter tags in a narrow multiselect column scroll horizontally inside the input, and wide tables on `760px` scroll horizontally inside their card border.

## 2026-12-21 — Phase 6: PDF & Sync Checks
- ReportLab built-in `Helvetica` lacked the `₹` glyph; switched to matplotlib's bundled `DejaVuSans` TTF (verified `₹`, `−`, `χ`, `²`, `≥`, `→` glyphs).
- First PDF draft rendered 8 pages with `fig3` legend overlapping Hyderabad's `37.4` label; raised legend above plot (`ncol=2`), widened header column, tightened table padding → 7 pages (and 5 pages in the pre-`questions.md` draft).
- PowerShell inline f-string parsing error during an initial stress-test one-liner; moved checks into `src/challenge_check.py`.
- Draft Data Quality KPI tile (`dq4`) had a hardcoded subtraction (`- 1133 - 2569`); replaced with dynamic lookup from `phase1_cleaning_log.csv` Step 5 before running.

## 2026-12-22 — Competition Enhancement Pass (Phases 2–11)
- **Patsy formula key error & rank deficiency** in `src/experiment_extras.py`: `treat:C(week_num, Treatment(reference=8))` produced unexpected column names and a `SingularMatrixWarning`; replaced with explicit binary `tw_1..tw_16` indicators (omitting reference W8) for a clean zero-warning event-study run.
- **Missing `import math`** in `src/recommendations.py`: caught while reviewing the file and added at module top.
- **DuckDB lazy-view lock order** in `src/ai_analyst.py`: creating lazy `VIEW`s over `read_csv_auto(...)` and then running `SET enable_external_access = false` blocked DuckDB from reading its own approved views (`TypeError: 'NoneType' object is not subscriptable`); fixed by materializing approved tables in memory with `CREATE TABLE` *before* locking external access.
- **AI Analyst intent/eval bugs** caught by `src/eval_ai_analyst.py` (rose from `30/44` to `44/44`): (a) validator checked display SQL (`orders_econ`) instead of runtime `executed_sql` (`phase3_answers`); (b) bare `"did"` substring matched English `"Did free delivery..."` and `"How did the forecast..."` (switched to word-boundary regexes); (c) `"break[- ]even"` missed `"breaks even"` (changed to `breaks?[- ]even`); (d) added explicit `"28-day"` wording to `bonus1_cross_daypart` response text.
- **Banned dev-note string in docstring**: `tests/test_dashboard.py` caught `"data/app/"` inside `_fallback_sim_baselines`'s docstring in `app/streamlit_app.py`; reworded to `"committed app files"`.
- **Guessed dict keys in Decision expander**: `SCENARIO_META[k]["short"]` and `c["scaled_deliv_per_sn"]` / `c["breakeven_per_sn"]` threw `KeyError` in `AppTest`; checked `src/accounting.py` and `src/recommendations.py` and fixed to `"short_label"`, `"observed_orders_sn"`, and `"breakeven_orders_sn"`.
- **PDF build schema & layout fixes** in `src/build_report.py`: updated `fig4` column names (`order_date_ist`, `kind="Historical"/"Forecast"`, `delivered_orders`) and `store_night_summary` keys (`store_night_rows`, `total_fixed_cost_inr`, `zero_placed_store_nights`, `zero_delivered_store_nights`), tightened Section 5A/5B/7 padding to eliminate a 1-row orphan page (11 → 10 clean pages), and wrapped Section 9C cells in `Paragraph` while fixing literal `&amp;`.

## 2026-12-22 — Security Audit, Analytical Corrections, UI Polish & Fault-Injection (Prompts 1–3)
- **Comma-join & function SQL allowlist bypass** *(caught by live adversarial audit probes)*: `validate_sql()` regex checked only the first table after `FROM`, allowing `FROM cube_orders, duckdb_settings()` and `FROM cube_orders, information_schema.tables` plus `current_setting('threads')`. Replaced with DuckDB AST validation (`json_serialize_sql()`) using strict positive allowlists for statements, tables, columns, and functions.
- **DuckDB 2.0 CTE AST key & trailing comment wrapper bug** *(caught by `tests/test_enhancements.py` during clean-env rebuild)*: CTE body lives under `query_node` (not `query.node`), and wrapping SQL ending in `-- comment` on the same line commented out `) AS _safe_q`. Fixed both in `src/ai_analyst.py`.
- **`exp_01` wrong-row selection** *(caught by refactoring hardcoded AI prose)*: `metric.str.startswith("CM pre")` matched Delta-method per-order `−₹24.70` instead of CUPED per-customer `−₹12.73`. Added explicit `method.str.startswith("CUPED")` filter and `fmt_pvalue()`.
- **Non-overlapping block bootstrap skewness** *(caught by `test_forecast_reconciliation_and_no_leakage`)*: `n_blocks=4` caused 12/112 daily rows to have `forecast_orders > hi_80`. Switched to a circular 7-day 4-city vector block bootstrap (`28` overlapping blocks, `4,000` draws).
- **Wrong JSON key (`nights_since_launch` → `post_launch_nights`)** caught running `src/build_report.py`; fixed in `src/build_report.py` and `app/streamlit_app.py`.
- **Vacuous LLM explanation fallback** *(caught by fault-injection test)*: non-JSON apology text containing zero numbers passed `_verify_numbers_grounded()` vacuously when routing had already failed. Updated `src/ai_analyst.py` to skip step 6 whenever `llm_fallback_reason is not None`.
- **`StreamlitAPIException` on filter preset buttons** *(reported by user traceback)*: buttons mutating `st.session_state["flt_*"]` after widget instantiation threw an error. Moved updates into an `on_click=_apply_preset` callback in `app/streamlit_app.py`.
- **Cosmetic PDF catches** *(visual inspection of `page-01` & `page-10`)*: moved `fig4` legend above plot, changed `9C` title from hardcoded `44-Question` to dynamic `55-Question`, and cleaned `p=< 1e-300` → `p < 1e-300`.

## 2026-12-25 — Live Gemini Verification & Routing Hardening
- **Deprecated Gemini model defaults** *(caught on first live API check)*: `gemini-2.0-flash` returned HTTP 404 (`no longer available`) and `gemini-2.5-flash-lite` returned HTTP 404 (`no longer available to new users`); updated default in `src/ai_analyst.py` to active alias `gemini-flash-lite-latest` (verified HTTP 200).
- **Live tool-routing & partial-sample issues** *(caught during initial live Gemini E2E test)*: without tool descriptions, Gemini routed profitability to `store_night_fact` (and quoted a min/max range from `head(12)`, omitting `SBEN01`) and routed free-delivery RCT to `did_launch` (non-randomised store launch DiD). Fixed `_llm_select_tool()` with exact `ALLOWED_TOOLS` descriptions, added a partial-sample caution to `_llm_explain_verified()`, and added a per-answer `Live AI` / `Verified local analytics` badge in `app/extra_pages.py`.
- **Controlled final live verification (`4/6` authorized calls):** both end-to-end tests passed live (`day_night_overview` `11.4 s` and `experiment_summary` `10.6 s`, `llm_verified=True`, exact DuckDB numbers). Full 55-Q suite was not run against a paid API; OpenAI remains unverified (no key).
