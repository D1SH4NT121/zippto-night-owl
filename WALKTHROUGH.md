# Judge & Interview Walkthrough — Zippto Night Owl

15 likely questions with concise, evidence-backed answers grounded strictly in repository outputs.

---

### 1. Why did you treat night delivery and free delivery as two separate decisions?
Because keeping `00:00–04:00 IST` stores open and waiving the `₹25` delivery fee solve different problems. The fee waiver was randomised across `42,000` customers and unambiguously destroys margin (`−₹12.73/customer`, lift faded to `−0.03%` by Week 8). Even after charging `₹25`, night delivery economics depend on order density per store-night (`₹2,300` fixed store cost), which varies dramatically by city.

### 2. What were the biggest data quality traps in the raw `orders.csv`?
(1) `3,702` duplicate rows (`1,133` exact + `2,569` partial/cross-source). (2) `102,224` raw `legacy_pos` rows stamped in UTC (`Z`), placing `6,901` unique morning orders (`06:00–09:59 IST`) falsely into `00:00–03:59`. (3) `10,005` refund rows (`-R`, negative GMV, logged exactly `+6.0h` after parent orders) creating false post-midnight rows, `₹0` control fees, and the `36`-row spill onto `2026-11-23`. (4) `13` city spellings for `4` cities and `900` unique QA test orders (`917` pre-dedup).

### 3. Why did the initial brief claim night orders existed before launch and at non-night stores?
Those were artifacts of uncleaned data: `2,946` refund rows (`-R`) logged `+6.0h` after evening orders plus `6,901` unique UTC morning orders. After separating refunds and converting UTC → IST, **0** real orders fall in `00:00–04:00 IST` pre-launch or at `night_enabled=False` stores.

### 4. Why are there three accounting scenarios (A, B, C) instead of one?
`cost_sheet.json` literally states `22% × (GMV − discount) + delivery fee` (**Scenario A**: `−₹21.52/order`). Our primary business baseline deducts the 22% goods margin on refunds (**Scenario B**: `−₹24.36/order`). A conservative full-refund liability test deducts 100% of refunded GMV (**Scenario C**: `−₹34.44/order`). Night is positive before store cost and negative after store cost in **all three**, and Hyderabad is worst in all three.

### 5. How do you guarantee zero-order or zero-delivery store-nights don't disappear or distort averages?
`src/accounting.py` builds `store_night_fact.parquet` from the full Cartesian grid of eligible `night_enabled` stores × post-launch operating dates (`16 × 56 = 896` rows). Every row carries `₹2,300` fixed cost even if `delivered_orders == 0`, and per-order CM is `NaN` (undefined) rather than `0`. Synthetic unit tests in `tests/test_enhancements.py` verify both zero-order and zero-delivery cases.

### 6. Why did you catch and fix the Mumbai break-even claim?
An earlier table multiplied *blended actual volume* (which included ~50% `free_delivery` orders boosted by the `₹0` waiver) by the `₹25` margin, falsely showing Mumbai profitable (`+₹11,932`). Recomputing with **control-only (`₹25` paying group)** night orders per assigned customer scaled to all customers showed Mumbai actually loses `−₹3,876/4 weeks` in Weeks 5–8 (`37.30` vs `37.9` BE; exact break-even fee `₹25.93`).

### 7. Why is the randomised experiment analysed at the customer level, not the order level?
Randomisation happened at the **customer** level (`N = 42,000`). Analysing at the order level ignores zero-order customers (`4,420` overall, `33,032` night) and induces selection bias because treatment changes *how many* orders a customer places.

### 8. How should we interpret the overall CM result (`−₹6.32/cust`) under multiple testing?
Its unadjusted p-value is `0.0180` and Benjamini–Hochberg FDR `q = 0.0386` (significant at 5%), **but** it does not survive stricter Bonferroni correction (`p = 0.2702`). By contrast, the night CM loss (`−₹12.73/cust`, `p = 7.99e-54`) survives every correction comfortably.

### 9. How was the fixed night store cost allocated to each experiment arm?
For causal comparison, we split `₹20,60,800` equally per assigned customer (`₹49.07/cust`) because fixed store cost does not vary with treatment — it cancels cleanly in `T − C`. Order-based allocation penalises whichever arm places more orders (`₹52.40` vs `₹45.70`).

### 10. How could the experiment result still be wrong?
(1) **Interference (SUTVA):** Both arms share `240` riders and `16` night stores. (2) **Contamination:** Household members in opposite arms may share accounts. (3) **Short festive window:** 8 weeks in Oct–Nov cannot measure long-term habit or churn. (4) **No session data:** Conversion uses assigned customers, not app visits. (5) **Tiny pre-period imbalances** (conversion `SMD = +0.0306`, tenure `SMD = −0.0255`) — controlled via CUPED.

### 11. Why wasn't night launch analysed with the same RCT method as the fee waiver?
Because Zippto non-randomly chose 16 of 28 stores for night delivery. We used store-level **Difference-in-Differences** (`+33.23` all-hours delivered orders/store-day, `p < 0.0001`; day-only `+0.48`, `p = 0.4347`) checked with TWFE and an event study, while explicitly noting non-random store selection and small cluster count (`G = 28`).

### 12. Do night customers subsequently buy more during the daytime? (Bonus 1)
Our right-censored **adoption-week risk-set matched DiD** across `Launch W1–W4` (identical 28-day calendar windows, zero look-ahead bias, stratified on city × tenure quartile × prior daytime order bin) finds **`+0.0105` orders (`95% CI [-0.0283, +0.0494], p = 0.5952`)** and **`+₹0.54` CM (`95% CI [-4.03, +5.11], p = 0.8181`)** — no clear observational spillover. The randomized RCT daytime estimate is `+0.0368` orders (`p = 0.1119`) and `+₹6.40` CM (`p = 0.0120`, Bonf `p = 0.1797`). We do **not** claim night adoption causally grows daytime demand.

### 13. How did you validate the 4-week demand forecast without leakage? (Bonus 2)
Using **rolling-origin time-series backtesting** (origins at day `28, 35, 42, 49`, predicting next `7` days each — zero random splits, zero future leakage). Additive weekly **Exponential Smoothing** won at the **city level** (`7.87%` vs `8.99%` Naive and `8.64%` Ridge city-day WAPE), while **Ridge** achieved the lowest aggregate total-day WAPE (`3.20%` vs `3.66%` Naive and `3.81%` ETS). Aggregate `80%` prediction intervals (`[14,147, 14,493]`) use a **circular 7-day 4-city vector block bootstrap** (`4,000` draws) rather than naive summed city bounds. Conditional `₹25` estimates (`13,766`, `[13,650, 13,881]`) apply normalized W5–W8 weekday profiles.

### 14. How is the Ask-the-Data AI assistant kept safe and grounded? (Bonus 3)
DuckDB materializes **only approved aggregated tables** in RAM and then locks `SET enable_external_access = false` + `SET lock_configuration = true`, with an enforceable `5s` `con.interrupt()` timeout and wrapped outer `LIMIT 200`. Validation uses **DuckDB's own AST parser** (`json_serialize_sql`) with strict positive allowlists for statements, tables (incl. comma joins), columns, and functions. **Three-bucket status:** `55/55 (100.0%)` curated deterministic eval (`16/16` security blocks, `184.4 ms` median), `12/12` mocked provider fault-injection tests (incl. `max_tokens=256`, `500`-char cap, `12 req/min` rate limiter), and **live Gemini (`gemini-flash-lite-latest`) verified on 2/2 targeted E2E queries** (`day_night_overview` + `experiment_summary`, `4` HTTP calls, exact DuckDB grounding; OpenAI unverified, full 55-Q suite not run against paid API).

### 15. What makes Bengaluru stay "Keep" fragile?
Bengaluru clears break-even at `₹25` under the primary rule (`+₹18,841/4 wks`) and `Sens 1` (`+₹6,898/4 wks`), but **flips to `−₹30,273/4 wks`** if Zippto absorbs 100% of refunded GMV instead of only the 22% margin (`Sens 2`). Confirming refund accounting policy is the single biggest decision condition.
