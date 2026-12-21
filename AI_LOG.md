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
