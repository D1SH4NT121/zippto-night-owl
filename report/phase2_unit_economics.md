# Phase 2: Unit Economics Summary (Revised Primary Rules)

## Canonical Definitions
- **GMV (excludes CANCELLED orders)**:
  - Gross GMV (delivered): **₹179,631,206.20** across **316,981** delivered orders
  - Refunds: **₹-3,374,553.45** across **10,005** refunded orders
  - Net GMV (delivered, net of refunds): **₹176,256,652.75**
  - *(Memo: excluded cancelled order value = ₹4,844,611.57 across 8,661 cancelled orders)*
- **Primary accounting rules**:
  - Cancelled: `₹0` revenue, `₹0` rider cost, `₹0` packaging cost.
  - Refunded: `net_revenue = 22% × (GMV − discount − |refund|) + delivery fee`; rider and packaging still apply.
  - Night store cost: `₹2,300` × `16` stores × `56` nights = **`₹2,060,800.00`** (`0` zero-order nights, `0` zero-delivered nights), spread over **delivered** night orders of each store-night.
- **Hour bands**: Night (00-04), Morning (06-11), Midday (11-17), Evening (17-22), Late Evening (22-00) (hours 04–06 IST closed, 0 orders).

## Day vs Night Overview (Per Delivered Order & Total ₹)
| day_or_night | placed_orders | delivered_orders | gross_gmv | net_gmv | aov_gross | net_rev_per_deliv | rider_per_deliv | pkg_per_deliv | cm_pre_per_deliv | night_cost_per_deliv | cm_post_per_deliv | cm_pre_total | night_store_cost | cm_post_total |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Day (06-00) | 295,046 | 287,638 | 165,691,051.94 | 162,695,496.77 | 576.04 | 136.85 | 34.81 | 7.00 | 95.03 | 0.00 | 95.03 | 27,335,395.28 | 0.00 | 27,335,395.28 |
| Night (00-04) | 30,596 | 29,343 | 13,940,154.26 | 13,561,155.98 | 475.08 | 110.87 | 58.00 | 7.00 | 45.87 | 70.23 | -24.36 | 1,345,906.95 | 2,060,800.00 | -714,893.05 |

## By Hour Band
| hour_band | delivered_orders | aov_gross | net_rev_per_deliv | rider_per_deliv | pkg_per_deliv | cm_pre_per_deliv | night_cost_per_deliv | cm_post_per_deliv | cm_pre_total | night_store_cost | cm_post_total |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Night (00-04) | 29,343 | 475.08 | 110.87 | 58.00 | 7.00 | 45.87 | 70.23 | -24.36 | 1,345,906.95 | 2,060,800.00 | -714,893.05 |
| Morning (06-11) | 43,570 | 575.25 | 136.64 | 34.00 | 7.00 | 95.64 | 0.00 | 95.64 | 4,166,910.98 | 0.00 | 4,166,910.98 |
| Midday (11-17) | 95,816 | 577.70 | 137.22 | 34.00 | 7.00 | 96.22 | 0.00 | 96.22 | 9,219,690.10 | 0.00 | 9,219,690.10 |
| Evening (17-22) | 119,079 | 574.97 | 136.62 | 34.00 | 7.00 | 95.62 | 0.00 | 95.62 | 11,386,503.02 | 0.00 | 11,386,503.02 |
| Late Evening (22-00) | 29,173 | 576.13 | 136.83 | 42.00 | 7.00 | 87.83 | 0.00 | 87.83 | 2,562,291.19 | 0.00 | 2,562,291.19 |

## By City (All Hours)
| city | delivered_orders | gross_gmv | net_gmv | cm_pre_per_deliv | night_cost_per_deliv | cm_post_per_deliv | cm_pre_total | night_store_cost | cm_post_total |
|---|---|---|---|---|---|---|---|---|---|
| Bengaluru | 107,135 | 60,680,176.29 | 59,512,051.51 | 90.34 | 4.81 | 85.53 | 9,678,676.17 | 515,200.00 | 9,163,476.17 |
| Gurugram | 56,772 | 32,270,773.85 | 31,669,992.81 | 90.85 | 9.07 | 81.77 | 5,157,656.72 | 515,200.00 | 4,642,456.72 |
| Hyderabad | 56,044 | 31,724,538.97 | 31,151,957.16 | 90.52 | 9.19 | 81.33 | 5,073,100.55 | 515,200.00 | 4,557,900.55 |
| Mumbai | 97,030 | 54,955,717.09 | 53,922,651.27 | 90.40 | 5.31 | 85.09 | 8,771,868.79 | 515,200.00 | 8,256,668.79 |

## By City × Day/Night
| city | day_or_night | delivered_orders | aov_gross | cm_pre_per_deliv | night_cost_per_deliv | cm_post_per_deliv | cm_pre_total | night_store_cost | cm_post_total |
|---|---|---|---|---|---|---|---|---|---|
| Bengaluru | Day (06-00) | 97,065 | 575.63 | 94.89 | 0.00 | 94.89 | 9,210,729.02 | 0.00 | 9,210,729.02 |
| Bengaluru | Night (00-04) | 10,070 | 477.32 | 46.47 | 51.16 | -4.69 | 467,947.14 | 515,200.00 | -47,252.86 |
| Gurugram | Day (06-00) | 51,533 | 578.29 | 95.52 | 0.00 | 95.52 | 4,922,678.63 | 0.00 | 4,922,678.63 |
| Gurugram | Night (00-04) | 5,239 | 471.39 | 44.85 | 98.34 | -53.49 | 234,978.10 | 515,200.00 | -280,221.90 |
| Hyderabad | Day (06-00) | 50,983 | 574.79 | 94.83 | 0.00 | 94.83 | 4,834,600.97 | 0.00 | 4,834,600.97 |
| Hyderabad | Night (00-04) | 5,061 | 478.21 | 47.12 | 101.80 | -54.67 | 238,499.58 | 515,200.00 | -276,700.42 |
| Mumbai | Day (06-00) | 88,057 | 575.90 | 95.02 | 0.00 | 95.02 | 8,367,386.66 | 0.00 | 8,367,386.66 |
| Mumbai | Night (00-04) | 8,973 | 472.94 | 45.08 | 57.42 | -12.34 | 404,482.13 | 515,200.00 | -110,717.87 |

## Full Hour Band × City Margin Table
| city | hour_band | placed_orders | delivered_orders | gross_gmv | net_gmv | aov_gross | net_rev_per_deliv | rider_per_deliv | pkg_per_deliv | cm_pre_per_deliv | night_cost_per_deliv | cm_post_per_deliv | cm_pre_total | night_store_cost | cm_post_total |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Bengaluru | Night (00-04) | 10,518 | 10,070 | 4,806,626.25 | 4,672,821.09 | 477.32 | 111.47 | 58.00 | 7.00 | 46.47 | 51.16 | -4.69 | 467,947.14 | 515,200.00 | -47,252.86 |
| Bengaluru | Morning (06-11) | 14,976 | 14,595 | 8,406,367.87 | 8,234,912.25 | 575.98 | 136.58 | 34.00 | 7.00 | 95.58 | 0.00 | 95.58 | 1,395,018.44 | 0.00 | 1,395,018.44 |
| Bengaluru | Midday (11-17) | 33,044 | 32,263 | 18,672,502.85 | 18,341,432.65 | 578.76 | 137.43 | 34.00 | 7.00 | 96.43 | 0.00 | 96.43 | 3,111,234.78 | 0.00 | 3,111,234.78 |
| Bengaluru | Evening (17-22) | 41,407 | 40,378 | 23,160,131.73 | 22,736,043.38 | 573.58 | 136.30 | 34.00 | 7.00 | 95.30 | 0.00 | 95.30 | 3,848,012.46 | 0.00 | 3,848,012.46 |
| Bengaluru | Late Evening (22-00) | 10,054 | 9,829 | 5,634,547.59 | 5,526,842.14 | 573.26 | 136.14 | 42.00 | 7.00 | 87.14 | 0.00 | 87.14 | 856,463.35 | 0.00 | 856,463.35 |
| Gurugram | Night (00-04) | 5,469 | 5,239 | 2,469,618.56 | 2,402,155.15 | 471.39 | 109.85 | 58.00 | 7.00 | 44.85 | 98.34 | -53.49 | 234,978.10 | 515,200.00 | -280,221.90 |
| Gurugram | Morning (06-11) | 7,949 | 7,780 | 4,471,762.52 | 4,387,181.87 | 574.78 | 136.47 | 34.00 | 7.00 | 95.47 | 0.00 | 95.47 | 742,748.03 | 0.00 | 742,748.03 |
| Gurugram | Midday (11-17) | 17,614 | 17,162 | 9,973,136.25 | 9,794,494.58 | 581.12 | 137.96 | 34.00 | 7.00 | 96.96 | 0.00 | 96.96 | 1,664,026.94 | 0.00 | 1,664,026.94 |
| Gurugram | Evening (17-22) | 21,877 | 21,330 | 12,319,362.50 | 12,096,702.70 | 577.56 | 137.11 | 34.00 | 7.00 | 96.11 | 0.00 | 96.11 | 2,050,080.33 | 0.00 | 2,050,080.33 |
| Gurugram | Late Evening (22-00) | 5,399 | 5,261 | 3,036,894.02 | 2,989,458.51 | 577.25 | 137.54 | 42.00 | 7.00 | 88.54 | 0.00 | 88.54 | 465,823.32 | 0.00 | 465,823.32 |
| Hyderabad | Night (00-04) | 5,257 | 5,061 | 2,420,228.80 | 2,362,027.70 | 478.21 | 112.12 | 58.00 | 7.00 | 47.12 | 101.80 | -54.67 | 238,499.58 | 515,200.00 | -276,700.42 |
| Hyderabad | Morning (06-11) | 8,087 | 7,864 | 4,503,214.40 | 4,424,151.90 | 572.64 | 136.09 | 34.00 | 7.00 | 95.09 | 0.00 | 95.09 | 747,818.36 | 0.00 | 747,818.36 |
| Hyderabad | Midday (11-17) | 17,528 | 17,066 | 9,806,239.91 | 9,635,670.54 | 574.61 | 136.65 | 34.00 | 7.00 | 95.65 | 0.00 | 95.65 | 1,632,342.77 | 0.00 | 1,632,342.77 |
| Hyderabad | Evening (17-22) | 21,569 | 20,966 | 12,052,760.09 | 11,838,906.70 | 574.87 | 136.62 | 34.00 | 7.00 | 95.62 | 0.00 | 95.62 | 2,004,725.96 | 0.00 | 2,004,725.96 |
| Hyderabad | Late Evening (22-00) | 5,230 | 5,087 | 2,942,095.77 | 2,891,200.32 | 578.36 | 137.40 | 42.00 | 7.00 | 88.40 | 0.00 | 88.40 | 449,713.87 | 0.00 | 449,713.87 |
| Mumbai | Night (00-04) | 9,352 | 8,973 | 4,243,680.65 | 4,124,152.04 | 472.94 | 110.08 | 58.00 | 7.00 | 45.08 | 57.42 | -12.34 | 404,482.13 | 515,200.00 | -110,717.87 |
| Mumbai | Morning (06-11) | 13,671 | 13,331 | 7,682,390.11 | 7,556,566.55 | 576.28 | 137.12 | 34.00 | 7.00 | 96.12 | 0.00 | 96.12 | 1,281,326.14 | 0.00 | 1,281,326.14 |
| Mumbai | Midday (11-17) | 30,060 | 29,325 | 16,901,129.23 | 16,586,726.88 | 576.34 | 136.89 | 34.00 | 7.00 | 95.89 | 0.00 | 95.89 | 2,812,085.61 | 0.00 | 2,812,085.61 |
| Mumbai | Evening (17-22) | 37,349 | 36,405 | 20,934,742.56 | 20,565,490.95 | 575.05 | 136.69 | 34.00 | 7.00 | 95.69 | 0.00 | 95.69 | 3,483,684.26 | 0.00 | 3,483,684.26 |
| Mumbai | Late Evening (22-00) | 9,232 | 8,996 | 5,193,774.54 | 5,089,714.85 | 577.34 | 136.85 | 42.00 | 7.00 | 87.85 | 0.00 | 87.85 | 790,290.65 | 0.00 | 790,290.65 |

## Night Orders by Experiment Group (Post-Launch)
| experiment_group | delivered_orders | aov_gross | avg_fee | net_rev_per_deliv | cm_pre_per_deliv | night_cost_per_deliv | cm_post_per_deliv | cm_pre_total | night_store_cost | cm_post_total |
|---|---|---|---|---|---|---|---|---|---|---|
| control | 13,589 | 474.54 | 25.00 | 124.13 | 59.13 | 70.30 | -11.17 | 803,518.29 | 955,309.47 | -151,791.18 |
| free_delivery | 15,754 | 475.54 | 0.00 | 99.43 | 34.43 | 70.17 | -35.74 | 542,388.66 | 1,105,490.53 | -563,101.87 |

## Sensitivity Analysis
| scenario | night_cm_pre_per_deliv | night_cm_post_per_deliv | night_cm_post_total_inr | ctrl_night_post_per_deliv | trt_night_post_per_deliv | day_cm_per_deliv | overall_cm_post_total_inr |
|---|---|---|---|---|---|---|---|
| Primary: cancelled=0 cost, refund=22% margin loss | 45.87 | -24.36 | -714,893.05 | -11.17 | -35.74 | 95.03 | 26,620,502.23 |
| Sens 1: cancelled incurs rider + packaging | 43.09 | -27.14 | -796,338.05 | -13.83 | -38.62 | 93.96 | 26,229,393.23 |
| Sens 2: full refund amount lost (100% of refund) | 35.79 | -34.44 | -1,010,511.71 | -21.29 | -45.78 | 86.91 | 23,988,350.54 |
| Sens 1+2: cancelled incurs cost + full refund lost | 33.02 | -37.21 | -1,091,956.71 | -23.95 | -48.65 | 85.83 | 23,597,241.54 |
| Ref: refund 22% with pro-rata discount | 45.93 | -24.30 | -713,096.02 | -11.11 | -35.69 | 95.08 | 26,635,785.62 |
| Ref: ignore refunds completely | 48.71 | -21.52 | -631,513.43 | -8.31 | -32.91 | 97.33 | 27,362,903.99 |

**Does the night conclusion change in any scenario?** All scenarios negative post fixed cost: `True`; all positive pre fixed cost: `True`.

## Night Break-Even Analysis (Delivered Orders per Store-Night)
- Actual average delivered night orders/store-night: **32.75** (placed: 34.15; delivery rate: 95.90%)
- Night CM pre fixed cost, **excluding delivery fee**: **₹34.29/delivered order**
- Required CM pre fixed cost at actual volume: **₹70.23/delivered order**
- Break-even delivery fee at actual volume: **₹35.94**

| scenario | fee_inr | cm_pre_per_deliv_inr | breakeven_deliv_per_store_night | actual_avg_deliv_per_store_night | gap_deliv_orders | breakeven_placed_equiv | profit_per_store_night_at_actual_vol_inr |
|---|---|---|---|---|---|---|---|
| Free delivery (Rs 0) | 0.00 | 34.29 | 67.10 | 32.75 | 34.30 | 69.90 | -1,177.03 |
| Blended actual (Rs 11.58) | 11.58 | 45.87 | 50.10 | 32.75 | 17.40 | 52.30 | -797.87 |
| Day-level fee (Rs 15) | 15.00 | 49.29 | 46.70 | 32.75 | 13.90 | 48.70 | -685.80 |
| Control night fee (Rs 25) | 25.00 | 59.29 | 38.80 | 32.75 | 6.00 | 40.40 | -358.31 |
| Fee Rs 30 | 30.00 | 64.29 | 35.80 | 32.75 | 3.00 | 37.30 | -194.56 |
| Fee Rs 35 | 35.00 | 69.29 | 33.20 | 32.75 | 0.40 | 34.60 | -30.82 |
| Fee Rs 40 | 40.00 | 74.29 | 31.00 | 32.75 | -1.80 | 32.30 | 132.93 |
| Fee Rs 50 | 50.00 | 84.29 | 27.30 | 32.75 | -5.50 | 28.50 | 460.42 |

## City-Level Night Break-Even at ₹25 Fee (Control-Scaled Counterfactual)

> **Correction**: Earlier draft multiplied *actual blended* volume (which includes ~50% `free_delivery` orders boosted by the ₹0 waiver) by ₹25 margin, overstating profit at ₹25. Below scales **control-group-only** night delivered orders per assigned customer to all assigned customers in each city.

**Assumptions:**
- Randomisation holds within each city, so `free_delivery` customers would order at the `control` rate if charged ₹25.
- No store capacity or rider-supply shift when moving everyone to ₹25 (if anything, lower volume slightly improves delivery speed).
- Weeks 5–8 (`2026-10-26` to `2026-11-22`, 28 nights) represent steady-state demand after the Weeks 1–4 novelty surge faded.
- Festive seasonality (Oct–Nov) and future promo changes are not adjusted out.

| window | city | store_nights | ctrl_deliv_per_cust | scaled_deliv_per_store_night | ctrl_cm_pre_per_deliv_inr | breakeven_deliv_per_store_night | gap_vs_breakeven_per_sn | projected_cm_post_total_inr | breaks_even_at_rs25 |
|---|---|---|---|---|---|---|---|---|---|
| All 8 wks (W1-W8 post) | Bengaluru | 224 | 0.66 | 42.64 | 58.82 | 39.10 | 3.54 | 46,640.40 | 1 |
| All 8 wks (W1-W8 post) | Gurugram | 224 | 0.63 | 21.10 | 58.06 | 39.60 | -18.52 | -240,784.30 | 0 |
| All 8 wks (W1-W8 post) | Hyderabad | 224 | 0.64 | 21.47 | 61.10 | 37.60 | -16.17 | -221,347.21 | 0 |
| All 8 wks (W1-W8 post) | Mumbai | 224 | 0.65 | 36.70 | 58.96 | 39.00 | -2.31 | -30,530.25 | 0 |
| All 8 wks (W1-W8 post) | ALL 4 CITIES | 896 | 0.65 | 30.48 | 59.13 | 38.90 | -8.42 | -446,021.36 | 0 |
| Steady state (W5-W8 post) | Bengaluru | 112 | 0.33 | 42.80 | 57.67 | 39.90 | 2.92 | 18,841.47 | 1 |
| Steady state (W5-W8 post) | Gurugram | 112 | 0.31 | 21.13 | 58.17 | 39.50 | -18.41 | -119,953.75 | 0 |
| Steady state (W5-W8 post) | Hyderabad | 112 | 0.33 | 21.68 | 61.50 | 37.40 | -15.72 | -108,245.51 | 0 |
| Steady state (W5-W8 post) | Mumbai | 112 | 0.33 | 37.30 | 60.73 | 37.90 | -0.57 | -3,876.37 | 0 |
| Steady state (W5-W8 post) | ALL 4 CITIES | 448 | 0.33 | 30.73 | 59.36 | 38.70 | -8.02 | -213,234.16 | 0 |

## City-Level Night Actual Blended vs Free-Delivery (Reference Only, Not ₹25 Counterfactual)
| city | fee_scenario | store_nights | avg_deliv_per_store_night | cm_pre_per_deliv_inr | breakeven_deliv_per_store_night | cm_post_total_at_actual_vol_inr |
|---|---|---|---|---|---|---|
| Bengaluru | Actual blended | 224 | 44.96 | 46.47 | 49.50 | -47,252.86 |
| Bengaluru | Free (Rs 0) | 224 | 44.96 | 34.72 | 66.20 | -165,527.86 |
| Gurugram | Actual blended | 224 | 23.39 | 44.85 | 51.30 | -280,221.90 |
| Gurugram | Free (Rs 0) | 224 | 23.39 | 33.47 | 68.70 | -339,846.90 |
| Hyderabad | Actual blended | 224 | 22.59 | 47.12 | 48.80 | -276,700.42 |
| Hyderabad | Free (Rs 0) | 224 | 22.59 | 35.24 | 65.30 | -336,850.42 |
| Mumbai | Actual blended | 224 | 40.06 | 45.08 | 51.00 | -110,717.87 |
| Mumbai | Free (Rs 0) | 224 | 40.06 | 33.75 | 68.20 | -212,392.87 |
