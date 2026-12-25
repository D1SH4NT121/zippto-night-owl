# Phase 4: Experiment Readout & Night Launch DiD

Two **separate** causal questions:
1. **Free-delivery fee waiver** (₹0 vs ₹25 at night only) — **randomised at the customer level** (`N = 42,000`, incl. zero-order customers).
2. **Night delivery launch** (00:00–04:00 IST) — **NOT randomised** (16 night-enabled stores vs 12 day-only stores) → **Difference-in-Differences (DiD)**.

---
## Part 1: Fee Waiver Experiment (Customer-Level)

- **Assigned customers**: `42,000` (`20,902` `control`, `21,098` `free_delivery`).
- **Zero delivered orders in post-launch**: `4,420` overall | `5,648` day | `33,032` night (all included in denominators!).
- **Conversion definition** *(no session data exists)*: `%` of assigned customers with `≥ 1` **delivered** order in the post-launch window (`2026-09-28` to `2026-11-22`).
- **How fixed night store cost (`₹2,060,800.00`) is allocated to each group**:
  - **Preferred for causal comparison (`assigned share`)**: split evenly per assigned customer (`₹2,060,800 / 42,000 = ₹49.07` each). Because night stores remain open regardless of which group a customer is in, fixed store cost does *not* vary with treatment — so it cancels out cleanly in `T − C`.
  - **Shown for transparency (`order alloc`)**: spreading each store-night's `₹2,300` over delivered orders gives `free_delivery` a higher allocated store-cost share (`₹52.40/cust` vs `₹45.70/cust`) *purely because it placed more orders* — that penalises the winning arm and should NOT be used for causal incremental profit.

### 1A. Randomisation & Balance Checks
- **Sample Ratio Mismatch (SRM)**: `21,098` vs `20,902` (`50.233%` treatment vs 50% expected); `χ² = 0.9147`, **`p = 0.3389`** → PASS (no SRM).
- **City balance**: `χ² = 2.4062` (`df=3`), **`p = 0.4925`** → PASS.

| variable | control_mean | treatment_mean | diff_t_minus_c | smd | p_value |
|---|---|---|---|---|---|
| Customer tenure (days at launch) | 256.5688 | 253.6172 | -2.9516 | -0.0255 | 0.0088|
| Pre-period conversion (>=1 deliv) | 0.8577 | 0.8682 | 0.0105 | 0.0306 | 0.0017|
| Pre-period delivered orders/customer | 3.4141 | 3.4076 | -0.0065 | -0.0021 | 0.8257|
| Pre-period gross GMV/customer (Rs) | 1,972.9106 | 1,961.7794 | -11.1312 | -0.0061 | 0.5337|
| Pre-period contribution margin/customer (Rs) | 325.9711 | 323.3703 | -2.6008 | -0.0083 | 0.3934|
| Pre-period AOV (Rs/deliv order) | 577.8675 | 575.7114 | -2.1560 | — | 0.1379|
| Pre-period CM (Rs/deliv order) | 95.4772 | 94.8975 | -0.5797 | — | 0.0742|

### 1B. Conversion Summary (Night, Day & Overall — ≥1 Delivered Order, No Session Data)
| segment | method | control | treatment | diff | rel_pct | ci_low | ci_high | p_raw | q_bh_fdr | p_bonferroni |
|---|---|---|---|---|---|---|---|---|---|---|
| Night (00-04) | Welch t-test (unadj) | 0.2120 | 0.2150 | 0.0040 | 1.6700 | -0.0040 | 0.0110 | 0.3773 | — | —|
| Night (00-04) | CUPED (cov=pre_conv_deliv) | 0.2120 | 0.2150 | 0.0030 | 1.6300 | -0.0040 | 0.0110 | 0.3877 | 0.5286 | 1.0000|
| Day (06-00) | Welch t-test (unadj) | 0.8650 | 0.8660 | 0.0000 | 0.0500 | -0.0060 | 0.0070 | 0.9049 | — | —|
| Day (06-00) | CUPED (cov=pre_conv_deliv) | 0.8670 | 0.8640 | -0.0030 | -0.2900 | -0.0090 | 0.0040 | 0.4310 | 0.5387 | 1.0000|
| Overall | Welch t-test (unadj) | 0.8950 | 0.8950 | 0.0000 | 0.0500 | -0.0050 | 0.0060 | 0.8909 | — | —|
| Overall | CUPED (cov=pre_conv_deliv) | 0.8960 | 0.8940 | -0.0020 | -0.2000 | -0.0080 | 0.0040 | 0.5282 | 0.6094 | 1.0000|

### 1C. Full Treatment Effects (Night, Day & Overall)
| segment | metric | method | control | treatment | diff | rel_pct | ci_low | ci_high | p_raw | q_bh_fdr | p_bonferroni | var_red_pct |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Night (00-04) | CM pre fixed / assigned cust (Rs) | Welch t-test (unadj) | 38.4420 | 25.7080 | -12.7340 | -33.1300 | -14.3470 | -11.1210 | 7.31e-54 | — | — | 0.0000|
| Night (00-04) | CM pre fixed / assigned cust (Rs) | CUPED (cov=pre_cm_pre) | 38.4400 | 25.7110 | -12.7290 | -33.1100 | -14.3420 | -11.1160 | 7.99e-54 | 5.99e-53 | 1.20e-52 | 0.0100|
| Night (00-04) | CM post fixed [assigned share] / cust (Rs) | Welch t-test (unadj) | -10.6240 | -23.3590 | -12.7340 | -119.8600 | -14.3470 | -11.1210 | 7.31e-54 | — | — | 0.0000|
| Night (00-04) | CM post fixed [assigned share] / cust (Rs) | CUPED (cov=pre_cm_pre) | -10.6270 | -23.3560 | -12.7290 | -119.7800 | -14.3420 | -11.1160 | 7.99e-54 | — | — | 0.0100|
| Night (00-04) | CM post fixed [order alloc] / cust (Rs) | Welch t-test (unadj) | -7.2620 | -26.6900 | -19.4280 | -267.5300 | -20.8070 | -18.0480 | 5.10e-166 | — | — | 0.0000|
| Night (00-04) | CM post fixed [order alloc] / cust (Rs) | CUPED (cov=pre_cm_pre) | -7.2630 | -26.6890 | -19.4270 | -267.4900 | -20.8060 | -18.0470 | 5.34e-166 | — | — | 0.0000|
| Night (00-04) | Conversion (>=1 deliv order) | Welch t-test (unadj) | 0.2120 | 0.2150 | 0.0040 | 1.6700 | -0.0040 | 0.0110 | 0.3773 | — | — | 0.0000|
| Night (00-04) | Conversion (>=1 deliv order) | CUPED (cov=pre_conv_deliv) | 0.2120 | 0.2150 | 0.0030 | 1.6300 | -0.0040 | 0.0110 | 0.3877 | 0.5286 | 1.0000 | 0.0000|
| Night (00-04) | Delivered orders / assigned cust | Welch t-test (unadj) | 0.6500 | 0.7470 | 0.0970 | 14.8500 | 0.0670 | 0.1260 | 1.66e-10 | — | — | 0.0000|
| Night (00-04) | Delivered orders / assigned cust | CUPED (cov=pre_deliv_orders) | 0.6500 | 0.7470 | 0.0970 | 14.8600 | 0.0670 | 0.1260 | 1.64e-10 | 6.15e-10 | 2.46e-09 | 0.0100|
| Night (00-04) | AOV gross (Rs / deliv order) | Delta method (+2000 boot) | 474.5430 | 475.5360 | 0.9930 | 0.2100 | -4.2060 | 6.1930 | 0.7081 | 0.7372 | 1.0000 | —|
| Night (00-04) | CM pre fixed (Rs / deliv order) | Delta method (+2000 boot) | 59.1300 | 34.4290 | -24.7010 | -41.7700 | -25.8620 | -23.5410 | < 1e-300 | < 1e-300 | < 1e-300 | —|
| Day (06-00) | CM / assigned cust (Rs) | Welch t-test (unadj) | 323.6760 | 328.6570 | 4.9810 | 1.5400 | -0.9870 | 10.9500 | 0.1019 | — | — | 0.0000|
| Day (06-00) | CM / assigned cust (Rs) | CUPED (cov=pre_cm_pre) | 322.9610 | 329.3650 | 6.4040 | 1.9800 | 1.4090 | 11.4000 | 0.0120 | 0.0300 | 0.1797 | 29.9500|
| Day (06-00) | Conversion (>=1 deliv order) | Welch t-test (unadj) | 0.8650 | 0.8660 | 0.0000 | 0.0500 | -0.0060 | 0.0070 | 0.9049 | — | — | 0.0000|
| Day (06-00) | Conversion (>=1 deliv order) | CUPED (cov=pre_conv_deliv) | 0.8670 | 0.8640 | -0.0030 | -0.2900 | -0.0090 | 0.0040 | 0.4310 | 0.5387 | 1.0000 | 7.8100|
| Day (06-00) | Delivered orders / assigned cust | Welch t-test (unadj) | 3.4210 | 3.4540 | 0.0330 | 0.9500 | -0.0260 | 0.0910 | 0.2752 | — | — | 0.0000|
| Day (06-00) | Delivered orders / assigned cust | CUPED (cov=pre_deliv_orders) | 3.4190 | 3.4560 | 0.0370 | 1.0800 | -0.0090 | 0.0820 | 0.1119 | 0.1679 | 1.0000 | 40.0600|
| Day (06-00) | AOV gross (Rs / deliv order) | Delta method (+2000 boot) | 574.0350 | 576.5430 | 2.5090 | 0.4400 | -0.3000 | 5.3170 | 0.0800 | 0.1429 | 1.0000 | —|
| Day (06-00) | CM (Rs / deliv order) | Delta method (+2000 boot) | 94.6060 | 95.1550 | 0.5480 | 0.5800 | -0.0770 | 1.1740 | 0.0857 | 0.1429 | 1.0000 | —|
| Overall | CM pre fixed / assigned cust (Rs) | Welch t-test (unadj) | 362.1180 | 354.3650 | -7.7530 | -2.1400 | -13.9340 | -1.5710 | 0.0140 | — | — | 0.0000|
| Overall | CM pre fixed / assigned cust (Rs) | CUPED (cov=pre_cm_pre) | 361.4010 | 355.0760 | -6.3250 | -1.7500 | -11.5660 | -1.0840 | 0.0180 | 0.0386 | 0.2702 | 28.1300|
| Overall | CM post fixed [assigned share] / cust (Rs) | Welch t-test (unadj) | 313.0510 | 305.2990 | -7.7530 | -2.4800 | -13.9340 | -1.5710 | 0.0140 | — | — | 0.0000|
| Overall | CM post fixed [assigned share] / cust (Rs) | CUPED (cov=pre_cm_pre) | 312.3340 | 306.0090 | -6.3250 | -2.0300 | -11.5660 | -1.0840 | 0.0180 | — | — | 28.1300|
| Overall | CM post fixed [order alloc] / cust (Rs) | Welch t-test (unadj) | 316.4140 | 301.9670 | -14.4460 | -4.5700 | -20.5790 | -8.3140 | 3.90e-06 | — | — | 0.0000|
| Overall | CM post fixed [order alloc] / cust (Rs) | CUPED (cov=pre_cm_pre) | 315.6980 | 302.6760 | -13.0220 | -4.1200 | -18.2110 | -7.8340 | 8.72e-07 | — | — | 28.4000|
| Overall | Conversion (>=1 deliv order) | Welch t-test (unadj) | 0.8950 | 0.8950 | 0.0000 | 0.0500 | -0.0050 | 0.0060 | 0.8909 | — | — | 0.0000|
| Overall | Conversion (>=1 deliv order) | CUPED (cov=pre_conv_deliv) | 0.8960 | 0.8940 | -0.0020 | -0.2000 | -0.0080 | 0.0040 | 0.5282 | 0.6094 | 1.0000 | 5.7200|
| Overall | Delivered orders / assigned cust | Welch t-test (unadj) | 4.0710 | 4.2010 | 0.1290 | 3.1700 | 0.0640 | 0.1950 | 0.0001 | — | — | 0.0000|
| Overall | Delivered orders / assigned cust | CUPED (cov=pre_deliv_orders) | 4.0690 | 4.2030 | 0.1330 | 3.2800 | 0.0790 | 0.1870 | 1.31e-06 | 3.92e-06 | 1.96e-05 | 32.3100|
| Overall | AOV gross (Rs / deliv order) | Delta method (+2000 boot) | 558.1480 | 558.5880 | 0.4400 | 0.0800 | -2.1330 | 3.0140 | 0.7372 | 0.7372 | 1.0000 | —|
| Overall | CM pre fixed (Rs / deliv order) | Delta method (+2000 boot) | 88.9410 | 84.3600 | -4.5810 | -5.1500 | -5.2240 | -3.9380 | 2.52e-44 | 1.26e-43 | 3.79e-43 | —|

- **Total incremental CM (pre fixed cost) across the `21,098` treatment customers (CUPED)**: Night = **`₹-268,557.58`** (`₹-12.73/cust`), Overall = **`₹-133,442.36`** (`₹-6.32/cust`).

### 1D. City Subgroup Check (Unadjusted Welch, Pre Fixed Cost)
| city | metric | n_control | n_treatment | control | treatment | diff | ci_low | ci_high | p_value |
|---|---|---|---|---|---|---|---|---|---|
| Bengaluru | Night (00-04) | 7,119 | 7,255 | 39.0873 | 26.1454 | -12.9419 | -15.6969 | -10.1868 | 0.0000|
| Bengaluru | Night (00-04) orders | 7,119 | 7,255 | 0.6646 | 0.7359 | 0.0713 | 0.0208 | 0.1219 | 0.0057|
| Bengaluru | Day (06-00) | 7,119 | 7,255 | 313.4075 | 327.6981 | 14.2907 | 4.2285 | 24.3528 | 0.0054|
| Bengaluru | Overall | 7,119 | 7,255 | 352.4948 | 353.8435 | 1.3488 | -9.0847 | 11.7823 | 0.8000|
| Gurugram | Night (00-04) | 3,798 | 3,729 | 36.4575 | 25.8816 | -10.5759 | -14.3651 | -6.7868 | 0.0000|
| Gurugram | Night (00-04) orders | 3,798 | 3,729 | 0.6280 | 0.7654 | 0.1374 | 0.0665 | 0.2083 | 0.0001|
| Gurugram | Day (06-00) | 3,798 | 3,729 | 323.9315 | 328.9910 | 5.0595 | -8.9352 | 19.0542 | 0.4785|
| Gurugram | Overall | 3,798 | 3,729 | 360.3890 | 354.8726 | -5.5164 | -19.9972 | 8.9644 | 0.4552|
| Hyderabad | Night (00-04) | 3,731 | 3,727 | 39.4010 | 24.5491 | -14.8519 | -18.7391 | -10.9648 | 0.0000|
| Hyderabad | Night (00-04) orders | 3,731 | 3,727 | 0.6449 | 0.7124 | 0.0675 | -0.0017 | 0.1367 | 0.0558|
| Hyderabad | Day (06-00) | 3,731 | 3,727 | 329.7805 | 321.2948 | -8.4857 | -22.6235 | 5.6521 | 0.2394|
| Hyderabad | Overall | 3,731 | 3,727 | 369.1815 | 345.8438 | -23.3376 | -37.9455 | -8.7298 | 0.0017|
| Mumbai | Night (00-04) | 6,254 | 6,387 | 38.3411 | 25.7863 | -12.5548 | -15.4808 | -9.6288 | 0.0000|
| Mumbai | Night (00-04) orders | 6,254 | 6,387 | 0.6503 | 0.7681 | 0.1178 | 0.0636 | 0.1720 | 0.0000|
| Mumbai | Day (06-00) | 6,254 | 6,387 | 331.5672 | 333.8479 | 2.2807 | -8.8256 | 13.3870 | 0.6873|
| Mumbai | Overall | 6,254 | 6,387 | 369.9083 | 359.6342 | -10.2741 | -21.7835 | 1.2354 | 0.0802|

### 1D. Novelty Effect (Weekly Effects & Trend Tests)
| exp_week | week_start | night_orders_c | night_orders_t | night_orders_diff | night_orders_se | night_orders_rel_pct | night_cm_diff | night_cm_se | day_orders_diff | day_orders_se | all_cm_diff | all_cm_se |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 2026-09-28 | 0.0794 | 0.1084 | 0.0290 | 0.0035 | 36.5735 | -0.8380 | 0.2189 | 0.0020 | 0.0071 | -0.0768 | 0.8105|
| 2 | 2026-10-05 | 0.0789 | 0.1003 | 0.0214 | 0.0033 | 27.1882 | -1.2628 | 0.2170 | -0.0019 | 0.0071 | -1.2264 | 0.8039|
| 3 | 2026-10-12 | 0.0851 | 0.0954 | 0.0103 | 0.0034 | 12.0466 | -1.7814 | 0.2162 | 0.0018 | 0.0071 | -1.3833 | 0.8007|
| 4 | 2026-10-19 | 0.0790 | 0.0904 | 0.0114 | 0.0032 | 14.4234 | -1.5859 | 0.2090 | 0.0039 | 0.0071 | -0.3653 | 0.8091|
| 5 | 2026-10-26 | 0.0801 | 0.0883 | 0.0082 | 0.0032 | 10.1906 | -1.7070 | 0.2114 | 0.0112 | 0.0070 | -0.3280 | 0.7983|
| 6 | 2026-11-02 | 0.0815 | 0.0917 | 0.0102 | 0.0033 | 12.5093 | -1.6316 | 0.2157 | 0.0003 | 0.0070 | -1.5181 | 0.7986|
| 7 | 2026-11-09 | 0.0819 | 0.0880 | 0.0061 | 0.0033 | 7.4668 | -1.7784 | 0.2087 | 0.0176 | 0.0071 | -0.5269 | 0.8103|
| 8 | 2026-11-16 | 0.0843 | 0.0842 | -0.0000 | 0.0032 | -0.0289 | -2.1489 | 0.2129 | -0.0023 | 0.0070 | -2.3278 | 0.8040|

**Linear trend tests (slope per experiment week):**
- `night_orders_per_cust`: W1–2 avg = `+0.0252`, W7–8 avg = `+0.0030` | WLS slope = `-0.00334` (`p = 0.0018`) | Clustered OLS slope = `-0.00337` (`p = 5.37e-14`)
- `night_cm_per_cust`: W1–2 avg = `-1.0504`, W7–8 avg = `-1.9637` | WLS slope = `-0.13496` (`p = 0.0074`) | Clustered OLS slope = `-0.13603` (`p = 1.30e-05`)
- `day_orders_per_cust`: W1–2 avg = `+0.0001`, W7–8 avg = `+0.0076` | WLS slope = `+0.00083` (`p = 0.4769`) | Clustered OLS slope = `+0.00083` (`p = 0.3956`)
- `all_cm_per_cust`: W1–2 avg = `-0.6516`, W7–8 avg = `-1.4274` | WLS slope = `-0.15033` (`p = 0.2318`) | Clustered OLS slope = `-0.15032` (`p = 0.1930`)

### 1E. How the Experiment Result Could Be Wrong (Threats to Validity)
- **Interference / rider-supply spillover (SUTVA)**: Both arms share the same `240` riders and `16` night stores. Extra orders from `free_delivery` could slow down delivery times for `control`.
- **Contamination / household sharing**: Same-city customers sharing addresses or phones could be assigned to opposite arms and route night orders through the `free_delivery` account.
- **Short duration (8 weeks)**: Too short to capture long-term habit formation or churn after a fee change.
- **Seasonality**: Post-launch (`2026-09-28` to `2026-11-22`) overlaps the Indian festive season (Navratri/Diwali period), so absolute demand and price sensitivity may differ in normal months.
- **Daytime cannibalisation**: Measured directly above in `Day (06-00)` — check whether daytime orders/CM dropped while night rose.
- **No session data**: Conversion is measured per *assigned customer*, not per *app visit* — cannot separate visit lift from checkout conversion lift.
- **Refund lag boundary**: Every refund logs exactly `+6.0h` later, and our file ends `2026-11-23 05:03 IST` — so orders on `2026-11-22` after ~`23:03 IST` (~`1` hour of data) could still generate refunds after export cutoff (negligible, ~0.05% of post-launch orders).

---
## Part 2: Night Launch Effect — Difference-in-Differences (Non-Randomised)

Comparing `16` night-enabled stores (`treat=1`) vs `12` day-only stores (`treat=0`), `8` weeks pre-launch (`W1–W8`) vs `8` weeks post-launch (`W9–W16`). Standard errors clustered by `store_id` (`28` stores).

### 2A. 2×2 Means & DiD Estimates
| outcome | ctrl_pre | ctrl_post | ctrl_delta | treat_pre | treat_post | treat_delta | did_estimate | se_store_cluster | ci_low | ci_high | p_value | fe_p_value |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| All-hours delivered orders / store-day | 91.24 | 91.68 | 0.44 | 91.46 | 125.13 | 33.68 | 33.23 | 2.70 | 27.93 | 38.53 | 0.00 | 0.00|
| All-hours gross GMV / store-day (Rs) | 52,614.28 | 52,626.84 | 12.56 | 52,757.37 | 68,793.05 | 16,035.68 | 16,023.12 | 1,277.86 | 13,518.57 | 18,527.67 | 0.00 | 0.00|
| All-hours net GMV / store-day (Rs) | 51,632.24 | 51,650.39 | 18.15 | 51,828.98 | 67,424.06 | 15,595.09 | 15,576.94 | 1,237.27 | 13,151.93 | 18,001.95 | 0.00 | 0.00|
| All-hours CM pre fixed / store-day (Rs) | 8,676.50 | 8,667.62 | -8.89 | 8,711.28 | 10,291.02 | 1,579.74 | 1,588.63 | 131.69 | 1,330.52 | 1,846.74 | 0.00 | 0.00|
| All-hours CM post fixed / store-day (Rs) | 8,676.50 | 8,667.62 | -8.89 | 8,711.28 | 7,991.02 | -720.26 | -711.37 | 131.69 | -969.48 | -453.26 | 0.00 | 0.00|
| Day-only delivered orders / store-day | 91.24 | 91.68 | 0.44 | 91.46 | 92.38 | 0.93 | 0.48 | 0.62 | -0.73 | 1.69 | 0.43 | 0.44|
| Day-only gross GMV / store-day (Rs) | 52,614.28 | 52,626.84 | 12.56 | 52,757.37 | 53,234.84 | 477.47 | 464.91 | 331.28 | -184.38 | 1,114.21 | 0.16 | 0.17|
| Day-only CM / store-day (Rs) | 8,676.50 | 8,667.62 | -8.89 | 8,711.28 | 8,788.89 | 77.61 | 86.50 | 55.59 | -22.45 | 195.45 | 0.12 | 0.13|

### 2B. Pre-Launch Parallel-Trends Test (W1–W8)
- `all_deliv`: pre-trend slope diff = `-0.1399` (SE `0.1732`, **`p = 0.4192`**) → PASS (parallel)
- `all_cm_pre`: pre-trend slope diff = `-2.6218` (SE `18.0016`, **`p = 0.8842`**) → PASS (parallel)
- `day_deliv`: pre-trend slope diff = `-0.1399` (SE `0.1732`, **`p = 0.4192`**) → PASS (parallel)

### 2C. Weekly Difference (Treated − Control Stores)
| week_num | period | all_deliv_diff | all_cm_pre_diff | all_cm_post_diff | day_deliv_diff |
|---|---|---|---|---|---|
| 1 | pre | 2.01 | 254.53 | 254.53 | 2.01|
| 2 | pre | -0.85 | -196.12 | -196.12 | -0.85|
| 3 | pre | -1.76 | -163.66 | -163.66 | -1.76|
| 4 | pre | 2.74 | 192.58 | 192.58 | 2.74|
| 5 | pre | 0.69 | 109.57 | 109.57 | 0.69|
| 6 | pre | 0.36 | 178.30 | 178.30 | 0.36|
| 7 | pre | -1.88 | -158.61 | -158.61 | -1.88|
| 8 | pre | 0.46 | 61.58 | 61.58 | 0.46|
| 9 | post | 36.29 | 1,632.05 | -667.95 | 1.06|
| 10 | post | 33.55 | 1,682.12 | -617.88 | -0.07|
| 11 | post | 33.35 | 1,620.83 | -679.17 | -0.50|
| 12 | post | 32.39 | 1,575.79 | -724.21 | 0.60|
| 13 | post | 32.31 | 1,499.18 | -800.82 | 0.72|
| 14 | post | 31.94 | 1,472.58 | -827.42 | -0.53|
| 15 | post | 32.00 | 1,584.57 | -715.43 | 0.15|
| 16 | post | 35.79 | 1,920.10 | -379.90 | 4.21|

### 2D. Limits of the Store-Level DiD
- **Non-random store selection**: Zippto chose `16` specific stores (4 per city) for night delivery — likely higher-volume or better-located stores (check `ctrl_pre` vs `treat_pre` above!).
- **Small cluster count (`28` stores)**: Store-clustered SEs can slightly under-cover confidence intervals when `G < 30`.
- **Rider / demand spillover**: Night-enabled and day-only stores share the same city pool and customers; if night cannibalises nearby day-only stores, DiD *overstates* the launch gain.
- **No fee-free counterfactual**: Post-launch night results blend `50%` `control` (`₹25`) and `50%` `free_delivery` (`₹0`) customers.
- **Seasonality confound**: Any macro shock affecting high-volume stores differently during Oct–Nov festive weeks would bias DiD.
