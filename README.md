<img src="app/assets/zippto_logo.png" alt="" width="68" align="right">

# Zippto Night Owl

**Should Zippto keep delivering after midnight, and who should pay the delivery fee?**

[Live dashboard](https://zippto-night-insight.streamlit.app/) · [CFO memo and full report](https://github.com/D1SH4NT121/zippto-night-owl/blob/main/report/report.pdf) · [12 answers and SQL](#12-business-questions) · [Run locally](#run-locally)

Zippto lost **₹7,14,893** on 29,343 night deliveries in the first eight weeks. Each delivery contributed ₹45.87 after rider and packaging costs. Keeping stores open overnight cost another ₹70.23 per delivery, leaving **a loss of ₹24.36 per order**.

In a randomised experiment with 42,000 customers, waiving the ₹25 fee increased night orders per assigned customer by **14.85%** but reduced night contribution by **₹12.73 per assigned customer**. By week eight, the two groups were ordering at almost the same rate.

**My recommendation is to restore the ₹25 fee and decide where to stay open city by city.** At the paying group's recent order rate, only Bengaluru covers its night store costs. Mumbai comes close enough to justify a four-week trial.

## Where I would keep stores open

All four cities lost money at night during the eight-week experiment. To estimate what would happen at ₹25, I used the paying group's order rate in each city during weeks 5–8 and applied it to all assigned customers. The four-week figures below are projections.

| City | Observed margin per night delivery | Projected 4-week contribution at ₹25 | Decision |
| --- | ---: | ---: | --- |
| Bengaluru | −₹4.69 | +₹18,841 | Continue while Finance confirms refund liability. |
| Mumbai | −₹12.34 | −₹3,876 | Trial ₹25 for four weeks. Target 38 deliveries per store per night. |
| Hyderabad | −₹54.67 | −₹1,08,246 | Pause the four-store operation. Test a smaller service area. |
| Gurugram | −₹53.49 | −₹1,19,954 | Pause the four-store operation. Check whether fewer stores can serve demand on time. |

![At ₹25, projected deliveries per store per night versus break-even are 42.8 versus 39.9 in Bengaluru, 37.3 versus 37.9 in Mumbai, 21.7 versus 37.4 in Hyderabad, and 21.1 versus 39.5 in Gurugram.](report/figures/fig3_city_breakeven_rs25.png)

**Mumbai is the closest call.** The estimated shortfall is 0.57 deliveries per store per night, or about four extra deliveries per store per week. That is the gap the trial needs to close. I would check actual contribution after store costs each week and watch the 15-minute promise. If cancellations also incur rider and packaging costs, the target rises to 40.

**Bengaluru depends on who pays for refunds.** If Zippto absorbs the full refunded amount, the projected four-week gain becomes a ₹30,273 loss. Before consolidating stores elsewhere, I would verify how much night cost can be avoided and whether riders can cover the extra distance.

[City calculations](data/app/phase2_city_breakeven_control_scaled.csv) · [Refund and cancellation scenarios](data/app/phase6_city_sensitivity_rs25.csv) · [Hub scenarios](data/app/phase6_hub_consolidation.csv)

## Explore the dashboard

To check the observed Mumbai counts in the [Streamlit app](https://zippto-night-insight.streamlit.app/), start on **Overview**.

1. Select **Night since launch**. The filtered count changes to **29,343** deliveries across weeks 9–16.
2. Choose **Mumbai** under City. The count falls to **8,973**. Select **Paid night fee (₹25)** to isolate **4,067** deliveries over the full eight weeks.
3. Open **Drill-down** to compare the four night stores and download the filtered breakdown. Use **Reset filters** to return to the full sample.

Cards marked **Fixed** keep the launch-period benchmark visible. Cards marked **Filtered** respond to city, hour band, week range and fee group. **Decision** and **Economics** explain the city projections. **Experiment**, **Customers**, **Forecast** and **Simulator** let you inspect the assumptions. **Data & Questions** exports answers and SQL.

## How a ₹475 basket becomes a ₹24 loss

I classified each order by the time it was placed. Night runs from 00:00 up to 04:00 IST, excluding 04:00. All other hours count as day. The post-launch window runs from 28 September through 22 November 2026.

| Calculation | Per delivered night order |
| --- | ---: |
| Gross merchandise value (GMV) | ₹475.08 |
| Discounts | −₹10.84 |
| Refunds | −₹12.92 |
| Goods margin at 22% of the remaining value | +₹99.29 |
| Average delivery fee collected across both groups | +₹11.58 |
| **Net revenue** | **₹110.87** |
| Rider | −₹58.00 |
| Packaging | −₹7.00 |
| **Contribution before night store costs** | **₹45.87** |
| Night store cost | −₹70.23 |
| **Contribution after night store costs** | **−₹24.36** |

Each of 16 stores costs ₹2,300 per night for 56 nights. The model counts all **896 store-nights** before allocating ₹20,60,800 across deliveries. An empty store-night still incurs its cost. All 896 had deliveries in this sample, so the [tests](tests/test_enhancements.py) also cover a synthetic empty night.

The main calculation deducts refunds before applying the 22% goods margin and assigns no revenue or variable cost to cancellations. The conclusion holds across all three [refund treatments](data/app/phase2_accounting_scenarios.csv). Ignoring refunds gives **−₹21.52** per order. Absorbing them in full gives **−₹34.44**.

[Accounting code](src/accounting.py) · [Unit economics SQL](sql/phase2_unit_economics.sql) · [City and hour-band breakdown for all 16 weeks](data/app/phase2_by_city_hour_band.csv)

## What free delivery changed

Zippto randomly assigned **21,098 customers to free delivery** and **20,902 to the ₹25 fee**. I kept all 42,000 customers in their assigned groups, including 33,032 who had no night deliveries. Restricting the analysis to buyers would lose the effect on first purchases.

| Eight-week night outcome | ₹25 fee | Free | Free minus paid | 95% confidence interval for the difference | Raw p-value |
| --- | ---: | ---: | ---: | ---: | ---: |
| Orders per assigned customer | 0.6501 | 0.7467 | +0.0966 | +0.0670 to +0.1262 | <0.001 |
| Customers with at least one delivery | 21.18% | 21.52% | +0.35 pp | −0.44 to +1.13 pp | 0.388 |
| Gross value per delivery | ₹474.54 | ₹475.54 | +₹0.99 | −₹4.21 to +₹6.19 | 0.708 |
| Contribution per assigned customer before store costs | ₹38.44 | ₹25.71 | **−₹12.73** | **−₹14.34 to −₹11.12** | <0.001 |

Order frequency rose. The evidence for attracting more night buyers or increasing basket size was weak. Weekly order lift fell from **+36.57% in week 1** to **−0.03% in week 8**. Eight weeks give little evidence of a lasting habit.

<details>
<summary>Randomisation, uncertainty and the separate store comparison</summary>

The assignment split was consistent with 50/50 (p = 0.339), and the two groups had a similar city mix (p = 0.493). Pre-launch conversion and customer tenure differed slightly. The largest absolute standardised difference among the reported customer-level checks was 0.031.

- The table uses raw orders per user for comparability with Q12. Conversion and contribution use pre-launch behaviour to adjust for baseline differences (CUPED). Differences use unrounded estimates. **pp** means percentage points.
- Basket value is total gross GMV divided by deliveries. The analysis uses the delta method and checks the interval with 2,000 customer-level bootstrap samples.
- Holding the store schedule constant gives both groups the same fixed cost per assigned customer. Allocating more fixed cost to the group that ordered more would distort the fee comparison.
- Across all hours, adjusted contribution fell by ₹6.32 per assigned customer (95% CI −₹11.57 to −₹1.08). This secondary result is sensitive to multiple testing. Its Bonferroni-adjusted p-value is 0.270.
- Only the fee waiver was randomised. A separate before-and-after comparison with daytime-only stores estimated 33.23 additional deliveries and ₹711.37 less contribution per store-day after night costs. Store selection and local demand could affect this comparison.

[Balance checks](data/app/phase4_balance.csv) · [Effect estimates and adjusted p-values](data/app/phase4_experiment_effects.csv) · [Weekly effects](data/app/phase4_novelty_weekly.csv) · [Store comparison](data/app/phase4_night_launch_did.csv)

</details>

## 12 business questions

The [brief](questions.md) uses cleaned, delivered orders since launch for Q2–Q9 and Q12. Q1 covers all 16 weeks from 3 August to 22 November 2026. Q10 and Q11 audit the original records. Each query below runs in DuckDB.

| # | Question | Answer | Query |
| ---: | --- | --- | --- |
| 1 | How many delivered orders remained? | **316,981** | [Q01](sql/q01_delivered_orders.sql) |
| 2 | Which cities led on net GMV after refunds? | 1. Bengaluru ₹3,21,23,771.74<br>2. Mumbai ₹2,91,64,027.49<br>3. Gurugram ₹1,70,17,372.66<br>4. Hyderabad ₹1,68,15,852.52 | [Q02](sql/q02_net_gmv_by_city.sql) |
| 3 | What share of deliveries were placed at night? | **16.89%** (29,343 of 173,726) | [Q03](sql/q03_night_share_pct.sql) |
| 4 | What was average order value before refunds? | Night ₹475.08 · Day ₹575.30 | [Q04](sql/q04_aov_since_launch.sql) |
| 5 | What share arrived within the promised time? | Night 80.31% · Day 66.58% | [Q05](sql/q05_on_time_pct.sql) |
| 6 | What was contribution per delivery after store costs? | Night **−₹24.36** · Day **+₹94.88** | [Q06](sql/q06_cm_per_order_since_launch.sql) |
| 7 | Which city lost the most per night order? | Hyderabad, **−₹54.67** | [Q07](sql/q07_worst_night_city.sql) |
| 8 | How many night customers ordered at night at least twice? | **85.72%** (7,687 of 8,968) | [Q08](sql/q08_night_repeat_rate.sql) |
| 9 | What percentage of gross GMV was refunded? | Night 2.72% · Day 1.81% | [Q09](sql/q09_refund_rate_since_launch.sql) |
| 10 | How many duplicate rows were removed? | **3,702** (1,133 exact and 2,569 repeated IDs) | [Q10](sql/q10_duplicates_removed.sql) |
| 11 | How many raw timestamps were in UTC? | **102,224** of 340,249 | [Q11](sql/q11_raw_utc_rows.sql) |
| 12 | How many night orders did each assigned user place on average? | Free 0.7467 · Paid 0.6501 · **+14.85%** | [Q12](sql/q12_experiment_night_orders.sql) |

The on-time benchmarks differ. Customers were promised 15 minutes at night and 10 during the day. The higher night percentage alone cannot show that night deliveries were faster.

[Answers with full SQL in one CSV](data/app/phase3_answers.csv) · [Query runner](src/run_questions.py) · [Metric definitions](DATA_DICTIONARY.md)

<details>
<summary>How 340,249 raw rows became 316,981 deliveries</summary>

| Step | Records affected | Records remaining |
| --- | ---: | ---: |
| Remove exact duplicate rows | 1,133 | 339,116 |
| Standardise 13 city spellings to four city names | 102,281 | 339,116 |
| Convert UTC timestamps to IST after exact deduplication | 102,044 | 339,116 |
| Resolve repeated order IDs after comparing the normalised records | 2,569 | 336,547 |
| Exclude test orders | 900 | 335,647 |
| Attach negative refund entries to their original deliveries | 10,005 | 325,642 |
| Exclude cancellations from delivered-order metrics | 8,661 | **316,981** |

A timestamp of `01:00Z` means 06:30 IST. Treating it as local time would move a morning order into the night window. The pipeline converts timestamps ending in `Z` and treats timezone-free app timestamps as IST. It assigns refunds to the original order's time and city.

[Cleaning code](src/clean.py) · [Audit log with before and after counts](data/app/phase1_cleaning_log.csv) · [Integrity checks](data/app/phase1_extra_checks.json)

</details>

## Did night delivery build a habit?

The 85.72% repeat rate describes customers who had already tried night delivery. To check whether they also ordered more during the day, I compared early adopters with customers who had yet to order at night in the same week. The matched comparison estimated **0.0105 extra daytime orders per customer over 28 days** (p = 0.595). That is too little evidence to count future daytime purchases against today's night losses.

The comparison is observational. People who choose to order at night may differ from other customers in ways the data cannot capture. [Cohort method](src/customer_intelligence.py) · [Results by adoption week](data/app/bonus1_risk_set_cohorts.csv)

## Four-week demand forecast

For 23 November to 20 December 2026, the forecast is **14,318 night deliveries** if the original mix of free and paid delivery continues. The estimated 80% prediction interval is **14,147–14,493**. Under the separate ₹25 scenario, projected volume falls to **13,766**.

![Daily night deliveries across all four cities, followed by a four-week forecast and a separate projection with the ₹25 fee restored.](report/figures/fig4_night_forecast.png)

I tested three models over four successive one-week windows. Exponential smoothing had the lowest weighted absolute percentage error across city-days (7.87%). Ridge regression performed best on the combined daily total (3.20%). I used the city forecasts so the operational plan adds up to the network total.

The intervals resample seven-day blocks of errors across all four cities together. With only eight weeks of history, a change in price, store coverage or seasonal demand could take orders outside those bands.

[Forecast code](src/forecast.py) · [Backtest comparison](data/app/bonus2_model_comparison.csv) · [City forecasts](data/app/bonus2_forecast_summary.csv) · [Scenario calculator](src/simulator.py)

## Ask the Data

The dashboard answers supported questions locally without an API key. Try **“What happens if we lose the full refund amount?”** or **“What happened to the novelty lift by Week 8?”** The answer includes the supporting evidence. You can also enter a read-only SQL query against approved tables.

[The assistant](src/ai_analyst.py) checks the parsed SQL against approved tables, columns and functions. DuckDB runs in memory with external access disabled and a 200-row result limit. An optional language model can select a tool and explain the result. If the model fails or its figures cannot be verified, the app can return the local answer.

The [local evaluation](data/app/bonus3_ai_eval.csv) passed **55 of 55** curated cases covering 34 supported questions, 5 questions with insufficient data and 16 blocked requests. The [development log](AI_LOG.md) records two live Gemini checks. The full evaluation used local routing, and live OpenAI responses remain unverified.

### Where AI helped and where I corrected it

I used Antigravity and Claude to draft Python, SQL, tests, dashboard components and report sections. I checked the results against raw records, compared DuckDB with pandas and reviewed the cost assumptions behind each recommendation.

An early AI-assisted calculation applied a ₹25 fee to the observed mix of free and paid orders. That kept the extra demand generated by the waiver and made Mumbai look profitable. I rebuilt the projection using the paying group's order rate, scaled to the city's assigned population. With that correction, Mumbai falls **₹3,876 short over four weeks**. That is why I recommend a trial before committing to the service.

I also found a unit mismatch in the assistant's experiment answer. It picked the change per delivery (−₹24.70) when the question asked about the change per assigned customer (−₹12.73). The [corrected query logic](src/ai_analyst.py) selects the customer-level estimate explicitly.

## Run locally

[![Zippto Night Owl CI](https://github.com/D1SH4NT121/zippto-night-owl/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/D1SH4NT121/zippto-night-owl/actions/workflows/ci.yml)

Use **Python 3.12** and Git. The dashboard reads the files committed under [data/app](data/app/), so you can run it without downloading the raw dataset or configuring an AI provider.

```bash
git clone https://github.com/D1SH4NT121/zippto-night-owl.git
cd zippto-night-owl
```

**Windows PowerShell**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app/streamlit_app.py
```

**macOS or Linux**

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m streamlit run app/streamlit_app.py
```

Open [localhost:8501](http://localhost:8501) or the local URL printed by Streamlit. Stop the server with `Ctrl+C` before running the commands below in the same terminal.

### Rebuild the analysis and run the tests

The [pipeline](src/run_all.py) downloads [dataset v1.1](https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797833337810-zippto_night_owl_v1.1.zip) when needed. It cleans the orders, calculates margins, runs the SQL queries and experiment, builds the forecast, evaluates the assistant and regenerates the dashboard data and PDF. Run it from the repository root. It overwrites generated outputs, including `report/report.pdf`.

| Task | Windows PowerShell | macOS or Linux |
| --- | --- | --- |
| Full rebuild | `.\.venv\Scripts\python.exe src/run_all.py` | `.venv/bin/python src/run_all.py` |
| Rebuild with all input files already in `data/raw/` | `.\.venv\Scripts\python.exe src/run_all.py --skip-download` | `.venv/bin/python src/run_all.py --skip-download` |
| Run the 37 tests after a rebuild | `.\.venv\Scripts\python.exe -m pytest -q tests` | `.venv/bin/python -m pytest -q tests` |

A successful rebuild should reproduce 316,981 deliveries, 29,343 night deliveries and −₹7,14,893.05 in total night contribution. The [CI workflow](.github/workflows/ci.yml) rebuilds the project and runs all six test suites. Git excludes `data/raw/` and `data/processed/`.

<details>
<summary>Optional AI configuration and Streamlit deployment</summary>

For live explanations, set either `GEMINI_API_KEY` or `OPENAI_API_KEY` as an environment variable or a top-level entry in `.streamlit/secrets.toml`. Restart Streamlit. Keep credentials out of Git. A configured provider may receive the question and supporting data, and its usage limits and charges apply.

For Streamlit Community Cloud, select the `main` branch, `app/streamlit_app.py` as the entry point and Python 3.12. Use the deployment's Secrets settings for any provider credentials. The app uses the root [requirements file](requirements.txt) and committed dashboard data.

</details>

## Repository guide

I used Python and pandas to clean the data, DuckDB to query the resulting Parquet tables, and statsmodels and scikit-learn for the statistical analysis and forecasts. Streamlit and Plotly present the results, and ReportLab generates the PDF.

| To review | Start here |
| --- | --- |
| One-page CFO memo, results and SQL appendix | [Report](report/report.pdf) · [PDF generator](src/build_report.py) |
| Order cleaning and margin calculations | [Data quality](report/phase1_data_quality.md) · [Metrics](src/metrics.py) · [Unit economics](report/phase2_unit_economics.md) |
| Experiment design and statistical checks | [Customer analysis](src/experiment.py) · [Guardrails and event study](src/experiment_extras.py) · [Experiment report](report/phase4_experiment.md) |
| Dashboard and metric calculations | [Streamlit entry point](app/streamlit_app.py) · [Additional pages](app/extra_pages.py) · [Filtered metrics](src/dashboard_metrics.py) |
| Reproducibility and decisions | [Tests](tests/) · [AI log](AI_LOG.md) · [Project walkthrough](WALKTHROUGH.md) |

---

[Dishant](https://github.com/D1SH4NT121) · India AI Open, Round 2 · Data Analyst (Gen AI) · [Back to top](#zippto-night-owl)
