"""Bonus 2 (Phase 6): Four-week night demand & conditional profitability forecast.

Methodological safeguards:
  - Uses ONLY post-launch daily night demand (56 days: 2026-09-28 to 2026-11-22).
  - Simple, defensible models suited to short 8-week history (NO deep learning):
      1. Seasonal naive baseline (same day-of-week last week, 7-day lag)
      2. Exponential smoothing (Holt-Winters additive weekly seasonality)
      3. Ridge regression (city + day-of-week + linear trend)
  - Rolling-origin time-series backtesting (NO random splits, NO future leakage!):
      origins at day 28, 35, 42, 49 predicting next 7 days each (4 non-overlapping 1-week horizons).
  - Explicit model selection at BOTH levels:
      * City-level model: lowest city-day WAPE (falls back to Seasonal Naive on tie/worse) — used for
        reconciled bottom-up city & total point forecasts so cities sum EXACTLY to total.
      * Aggregate-level diagnostic: lowest total-day WAPE recorded transparently in comparison table.
  - Defensible aggregate & city prediction intervals via **7-day vector block bootstrap** of backtest
    residuals (N_SIM = 4,000, SEED = 42):
      * Samples full 4-city residual vectors in 7-day contiguous blocks -> preserves empirical
        cross-city error correlation AND within-week temporal autocorrelation!
      * Computes ALL 4 CITIES daily & 28-day bounds directly from summed simulated trajectories
        (NEVER by linearly summing city-level bounds, which assumes 100% correlation!).
  - Conditional ₹25 policy projection includes a normalized control-arm **weekday profile**
    (preserving exact W5–W8 steady-state mean) plus empirical joint-bootstrap uncertainty intervals
    (explicitly labeled CONDITIONAL — NOT a causal elasticity curve for untested fees!).
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.preprocessing import OneHotEncoder
from statsmodels.tsa.holtwinters import ExponentialSmoothing

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"
SEED = 42
HORIZON_DAYS = 28
N_SIM = 4000


def _seasonal_naive_predict(train: pd.Series, horizon: int) -> np.ndarray:
    """Predict future days using the last observed value from the same day of week."""
    vals = train.to_numpy(dtype=float)
    last7 = vals[-7:] if len(vals) >= 7 else np.full(7, float(vals.mean()))
    return np.array([last7[i % 7] for i in range(horizon)], dtype=float)


def _ets_predict(train: pd.Series, horizon: int) -> np.ndarray:
    """Simple additive weekly Exponential Smoothing; falls back to naive if optimization fails."""
    if len(train) < 14:
        return _seasonal_naive_predict(train, horizon)
    try:
        mod = ExponentialSmoothing(
            train.to_numpy(dtype=float),
            seasonal_periods=7,
            trend=None,
            seasonal="add",
            initialization_method="estimated",
        ).fit(optimized=True)
        preds = mod.forecast(horizon)
        return np.clip(np.asarray(preds, dtype=float), 0.0, None)
    except Exception:
        return _seasonal_naive_predict(train, horizon)


def _build_city_features(df: pd.DataFrame, enc: OneHotEncoder | None = None):
    cat = df[["city", "dow"]].astype(str)
    if enc is None:
        enc = OneHotEncoder(sparse_output=False, handle_unknown="ignore")
        X_cat = enc.fit_transform(cat)
    else:
        X_cat = enc.transform(cat)
    t_feat = df[["day_idx"]].to_numpy(dtype=float) / 56.0
    return np.hstack([X_cat, t_feat]), enc


def _ridge_city_predict(train_df: pd.DataFrame, test_df: pd.DataFrame, alpha: float = 10.0) -> np.ndarray:
    X_tr, enc = _build_city_features(train_df)
    y_tr = train_df["delivered_orders"].to_numpy(dtype=float)
    X_te, _ = _build_city_features(test_df, enc=enc)
    reg = Ridge(alpha=alpha, random_state=SEED)
    reg.fit(X_tr, y_tr)
    return np.clip(reg.predict(X_te), 0.0, None)


def _calc_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    abs_err = np.abs(y_true - y_pred)
    mae = float(abs_err.mean())
    rmse = float(math.sqrt(float(((y_true - y_pred) ** 2).mean())))
    denom = float(np.abs(y_true).sum())
    wape = float(abs_err.sum() / denom * 100.0) if denom > 0 else np.nan
    return {"mae": round(mae, 3), "rmse": round(rmse, 3), "wape_pct": round(wape, 2)}


def _joint_block_bootstrap(
    point_mat: np.ndarray,
    resid_blocks: list[np.ndarray],
    n_sim: int = N_SIM,
    seed: int = SEED,
) -> tuple[np.ndarray, np.ndarray]:
    """Simulate 28-day city trajectories by drawing 7-day 4-city residual vectors with replacement.

    Args:
        point_mat: shape (28, n_cities) point forecast matrix.
        resid_blocks: list of 7-day blocks, each shape (7, n_cities), centered empirical residuals.
    Returns:
        city_sims: shape (n_sim, 28, n_cities) clipped >= 0
        total_sims: shape (n_sim, 28) summed across cities on each simulated trajectory
    """
    rng = np.random.default_rng(seed)
    n_days, n_cities = point_mat.shape
    n_weeks = n_days // 7
    n_blocks = len(resid_blocks)
    block_arr = np.stack(resid_blocks, axis=0)  # (n_blocks, 7, n_cities)

    picks = rng.integers(0, n_blocks, size=(n_sim, n_weeks))
    sim_resids = np.concatenate([block_arr[picks[:, w]] for w in range(n_weeks)], axis=1)  # (n_sim, 28, n_cities)
    city_sims = np.clip(point_mat[None, :, :] + sim_resids, 0.0, None)
    total_sims = city_sims.sum(axis=2)
    return city_sims, total_sims


def run_forecast() -> dict:
    PROC.mkdir(parents=True, exist_ok=True)
    orders = pd.read_parquet(PROC / "orders_with_economics.parquet")
    stores = pd.read_parquet(PROC / "stores_clean.parquet")
    ctrl_be = pd.read_csv(PROC / "phase2_city_breakeven_control_scaled.csv")

    night_d = orders[orders["is_night"] & orders["is_delivered"]].copy()
    night_d["order_date_ist"] = pd.to_datetime(night_d["order_date_ist"])
    all_dates = pd.date_range("2026-09-28", "2026-11-22", freq="D")
    # Canonical night-enabled stores dimension (robust to zero-order stores!)
    night_stores = stores[stores["night_enabled"]].copy()
    cities = sorted(night_stores["city"].unique().tolist())
    n_stores_by_city = night_stores.groupby("city")["store_id"].nunique().to_dict()

    grid = pd.MultiIndex.from_product([all_dates, cities], names=["order_date_ist", "city"]).to_frame(index=False)
    daily_city = (
        night_d.groupby(["order_date_ist", "city"], observed=True)
        .agg(
            delivered_orders=("order_id", "count"),
            gross_gmv=("gmv", "sum"),
            cm_pre_total=("cm_pre_night_cost", "sum"),
            ctrl_delivered=("experiment_group", lambda s: (s == "control").sum()),
        )
        .reset_index()
    )
    hist = grid.merge(daily_city, on=["order_date_ist", "city"], how="left").fillna(0.0)
    hist["delivered_orders"] = hist["delivered_orders"].astype(int)
    hist["day_idx"] = (hist["order_date_ist"] - pd.Timestamp("2026-09-28")).dt.days
    hist["dow"] = hist["order_date_ist"].dt.dayofweek
    hist = hist.sort_values(["order_date_ist", "city"]).reset_index(drop=True)

    # Control-arm scaled daily series (for conditional ₹25 weekday profile & uncertainty!)
    cust = pd.read_parquet(PROC / "customers_clean.parquet")
    exp = pd.read_parquet(PROC / "experiment_clean.parquet")
    cc = exp.merge(cust[["customer_id", "city"]], on="customer_id").groupby(["city", "experiment_group"]).size().unstack(fill_value=0)
    scale_map = {c: float(cc.loc[c].sum() / cc.loc[c, "control"]) for c in cities}
    hist["ctrl_scaled_delivered"] = hist.apply(lambda r: r["ctrl_delivered"] * scale_map[r["city"]], axis=1)

    # Rolling-origin time-series backtesting (4 origins: day 28, 35, 42, 49 predicting next 7 days each)
    origins = [28, 35, 42, 49]
    bt_records = []
    for origin in origins:
        tr = hist[hist["day_idx"] < origin]
        te = hist[(hist["day_idx"] >= origin) & (hist["day_idx"] < origin + 7)].sort_values(["order_date_ist", "city"]).copy()
        te_dates = sorted(te["order_date_ist"].unique())

        sn_preds, ets_preds = [], []
        for city in cities:
            tc = tr[tr["city"] == city].sort_values("order_date_ist").set_index("order_date_ist")["delivered_orders"]
            sn_c = _seasonal_naive_predict(tc, len(te_dates))
            ets_c = _ets_predict(tc, len(te_dates))
            for dt, p_sn, p_ets in zip(te_dates, sn_c, ets_c):
                sn_preds.append((dt, city, p_sn))
                ets_preds.append((dt, city, p_ets))
        sn_df = pd.DataFrame(sn_preds, columns=["order_date_ist", "city", "pred_seasonal_naive"])
        ets_df = pd.DataFrame(ets_preds, columns=["order_date_ist", "city", "pred_ets"])
        te = te.merge(sn_df, on=["order_date_ist", "city"]).merge(ets_df, on=["order_date_ist", "city"])
        te["pred_ridge"] = _ridge_city_predict(tr, te, alpha=10.0)
        te["origin_day"] = origin
        bt_records.append(te[["origin_day", "order_date_ist", "city", "delivered_orders", "pred_seasonal_naive", "pred_ets", "pred_ridge"]])

    bt_df = pd.concat(bt_records, ignore_index=True)
    bt_df.to_csv(PROC / "bonus2_backtest_daily.csv", index=False)

    # Evaluate all 3 models at BOTH city-day AND aggregate total-day levels
    model_cols = [
        ("Seasonal Naive (7d lag)", "pred_seasonal_naive"),
        ("Exponential Smoothing (additive 7d)", "pred_ets"),
        ("Ridge Regression (city + weekday + trend)", "pred_ridge"),
    ]
    comp_rows = []
    tot_bt = bt_df.groupby("order_date_ist")[["delivered_orders", "pred_seasonal_naive", "pred_ets", "pred_ridge"]].sum().reset_index()
    for lbl, col in model_cols:
        mc = _calc_metrics(bt_df["delivered_orders"].to_numpy(float), bt_df[col].to_numpy(float))
        mt = _calc_metrics(tot_bt["delivered_orders"].to_numpy(float), tot_bt[col].to_numpy(float))
        comp_rows.append({
            "model": lbl,
            "col": col,
            "city_day_mae": mc["mae"],
            "city_day_rmse": mc["rmse"],
            "city_day_wape_pct": mc["wape_pct"],
            "total_day_mae": mt["mae"],
            "total_day_rmse": mt["rmse"],
            "total_day_wape_pct": mt["wape_pct"],
        })
    comp_df = pd.DataFrame(comp_rows)

    # Select city-level winner strictly by lowest city-day WAPE (fallback to Seasonal Naive on tie/worse)
    naive_city_wape = float(comp_df.loc[comp_df["col"] == "pred_seasonal_naive", "city_day_wape_pct"].iloc[0])
    best_city_row = comp_df.sort_values(["city_day_wape_pct", "city_day_mae"]).iloc[0]
    if float(best_city_row["city_day_wape_pct"]) < naive_city_wape:
        winner_col = str(best_city_row["col"])
        winner_name = str(best_city_row["model"])
    else:
        winner_col = "pred_seasonal_naive"
        winner_name = "Seasonal Naive (7d lag)"

    best_agg_row = comp_df.sort_values(["total_day_wape_pct", "total_day_mae"]).iloc[0]
    agg_winner_col = str(best_agg_row["col"])
    agg_winner_name = str(best_agg_row["model"])

    comp_df["is_selected"] = comp_df["col"] == winner_col
    comp_df["is_selected_aggregate"] = comp_df["col"] == agg_winner_col
    comp_df.to_csv(PROC / "bonus2_model_comparison.csv", index=False)

    # Build circular 7-day 4-city residual blocks (28 overlapping blocks over centered 28-day matrix!)
    # Preserves BOTH empirical cross-city error correlation AND within-week autocorrelation,
    # without the n_blocks=4 weekday-skew artifact where one day's 90th pct can sit below 0.
    bt_df["resid"] = bt_df["delivered_orders"].astype(float) - bt_df[winner_col].astype(float)
    resid_piv = bt_df.pivot(index="order_date_ist", columns="city", values="resid")[cities].sort_index()
    resid_piv_c = resid_piv - resid_piv.mean(axis=0)
    corr_mat = resid_piv_c.corr().round(3)
    resid_mat = resid_piv_c.to_numpy(dtype=float)
    n_r = len(resid_mat)
    resid_blocks = [resid_mat[np.arange(s, s + 7) % n_r] for s in range(n_r)]

    # Fit winning city-level model on FULL 56-day post-launch history -> predict next 28 days
    future_dates = pd.date_range("2026-11-23", periods=HORIZON_DAYS, freq="D")
    fut_grid = pd.MultiIndex.from_product([future_dates, cities], names=["order_date_ist", "city"]).to_frame(index=False)
    fut_grid["day_idx"] = (fut_grid["order_date_ist"] - pd.Timestamp("2026-09-28")).dt.days
    fut_grid["dow"] = fut_grid["order_date_ist"].dt.dayofweek
    fut_grid = fut_grid.sort_values(["order_date_ist", "city"]).reset_index(drop=True)

    if winner_col == "pred_ridge":
        fut_grid["forecast_orders"] = _ridge_city_predict(hist, fut_grid, alpha=10.0)
    elif winner_col == "pred_ets":
        preds = []
        for city in cities:
            tc = hist[hist["city"] == city].sort_values("order_date_ist").set_index("order_date_ist")["delivered_orders"]
            for dt, pv in zip(future_dates, _ets_predict(tc, HORIZON_DAYS)):
                preds.append((dt, city, pv))
        fut_grid = fut_grid.merge(pd.DataFrame(preds, columns=["order_date_ist", "city", "forecast_orders"]), on=["order_date_ist", "city"])
    else:
        preds = []
        for city in cities:
            tc = hist[hist["city"] == city].sort_values("order_date_ist").set_index("order_date_ist")["delivered_orders"]
            for dt, pv in zip(future_dates, _seasonal_naive_predict(tc, HORIZON_DAYS)):
                preds.append((dt, city, pv))
        fut_grid = fut_grid.merge(pd.DataFrame(preds, columns=["order_date_ist", "city", "forecast_orders"]), on=["order_date_ist", "city"])

    # Joint 4-city 7-day block bootstrap for blended forecast intervals
    pt_mat = fut_grid.pivot(index="order_date_ist", columns="city", values="forecast_orders")[cities].sort_index().to_numpy(dtype=float)
    city_sims, tot_sims = _joint_block_bootstrap(pt_mat, resid_blocks, n_sim=N_SIM, seed=SEED)

    # Extract daily city intervals from joint simulation
    c_lo80 = np.quantile(city_sims, 0.10, axis=0)
    c_hi80 = np.quantile(city_sims, 0.90, axis=0)
    c_lo95 = np.quantile(city_sims, 0.025, axis=0)
    c_hi95 = np.quantile(city_sims, 0.975, axis=0)

    fut_piv_idx = sorted(future_dates)
    int_rows = []
    for di, dt in enumerate(fut_piv_idx):
        for ci, city in enumerate(cities):
            int_rows.append({
                "order_date_ist": dt,
                "city": city,
                "lo_80": float(c_lo80[di, ci]),
                "hi_80": float(c_hi80[di, ci]),
                "lo_95": float(c_lo95[di, ci]),
                "hi_95": float(c_hi95[di, ci]),
            })
    fut_grid = fut_grid.merge(pd.DataFrame(int_rows), on=["order_date_ist", "city"])

    # Conditional ₹25 demand projection with normalized control-arm **weekday profile** & uncertainty!
    ss_ctrl = ctrl_be[ctrl_be["window"].str.startswith("Steady")].set_index("city")
    ctrl_ss_hist = hist[hist["day_idx"] >= 28].copy()  # Weeks 5–8 (28 days)
    dow_mult: dict[tuple[str, int], float] = {}
    ctrl_res_blocks: list[np.ndarray] = []
    ctrl_pt_mat = np.zeros((HORIZON_DAYS, len(cities)), dtype=float)

    for ci, city in enumerate(cities):
        ch = ctrl_ss_hist[ctrl_ss_hist["city"] == city].sort_values("order_date_ist")
        city_mean = float(ch["ctrl_scaled_delivered"].mean())
        dow_means = ch.groupby("dow")["ctrl_scaled_delivered"].mean().to_dict()
        raw_mults = [float(dow_means.get(d, city_mean)) / city_mean if city_mean > 0 else 1.0 for d in range(7)]
        norm_factor = sum(raw_mults) / 7.0 if sum(raw_mults) > 0 else 1.0
        for d in range(7):
            dow_mult[(city, d)] = raw_mults[d] / norm_factor
        # Target exact steady-state W5–W8 mean from phase2_city_breakeven_control_scaled
        target_daily = float(ss_ctrl.loc[city, "scaled_deliv_per_store_night"]) * n_stores_by_city[city]
        for di, dt in enumerate(fut_piv_idx):
            ctrl_pt_mat[di, ci] = target_daily * dow_mult[(city, dt.dayofweek)]

    # Build circular 7-day empirical 4-city residual blocks from W5–W8 control-scaled series around weekday profile
    ctrl_pred_map = {}
    for ci, city in enumerate(cities):
        target_daily = float(ss_ctrl.loc[city, "scaled_deliv_per_store_night"]) * n_stores_by_city[city]
        for d in range(7):
            ctrl_pred_map[(city, d)] = target_daily * dow_mult[(city, d)]
    ctrl_ss_hist["ctrl_exp"] = ctrl_ss_hist.apply(lambda r: ctrl_pred_map[(r["city"], int(r["dow"]))], axis=1)
    ctrl_ss_hist["ctrl_resid"] = ctrl_ss_hist["ctrl_scaled_delivered"] - ctrl_ss_hist["ctrl_exp"]
    ctrl_rpiv = ctrl_ss_hist.pivot(index="order_date_ist", columns="city", values="ctrl_resid")[cities].sort_index()
    ctrl_rpiv = ctrl_rpiv - ctrl_rpiv.mean(axis=0)
    ctrl_rmat = ctrl_rpiv.to_numpy(dtype=float)
    n_cr = len(ctrl_rmat)
    ctrl_res_blocks = [ctrl_rmat[np.arange(s, s + 7) % n_cr] for s in range(n_cr)]

    ctrl_city_sims, ctrl_tot_sims = _joint_block_bootstrap(ctrl_pt_mat, ctrl_res_blocks, n_sim=N_SIM, seed=SEED + 1)
    ctrl_c_lo80 = np.quantile(ctrl_city_sims, 0.10, axis=0)
    ctrl_c_hi80 = np.quantile(ctrl_city_sims, 0.90, axis=0)
    ctrl_c_lo95 = np.quantile(ctrl_city_sims, 0.025, axis=0)
    ctrl_c_hi95 = np.quantile(ctrl_city_sims, 0.975, axis=0)

    c_rows = []
    for di, dt in enumerate(fut_piv_idx):
        for ci, city in enumerate(cities):
            c_rows.append({
                "order_date_ist": dt,
                "city": city,
                "ctrl_rs25_orders": float(ctrl_pt_mat[di, ci]),
                "ctrl_rs25_lo_80": float(ctrl_c_lo80[di, ci]),
                "ctrl_rs25_hi_80": float(ctrl_c_hi80[di, ci]),
                "ctrl_rs25_lo_95": float(ctrl_c_lo95[di, ci]),
                "ctrl_rs25_hi_95": float(ctrl_c_hi95[di, ci]),
            })
    fut_grid = fut_grid.merge(pd.DataFrame(c_rows), on=["order_date_ist", "city"])

    # Conditional financial assumptions per city
    city_econ = (
        night_d.groupby("city")
        .agg(aov_gross=("gmv", "mean"), cm_pre_blended=("cm_pre_night_cost", "mean"))
        .to_dict(orient="index")
    )
    fut_grid["forecast_orders_per_sn"] = fut_grid.apply(lambda r: r["forecast_orders"] / n_stores_by_city[r["city"]], axis=1)
    fut_grid["forecast_gmv_blended"] = fut_grid.apply(lambda r: r["forecast_orders"] * city_econ[r["city"]]["aov_gross"], axis=1)
    fut_grid["forecast_cm_pre_blended"] = fut_grid.apply(lambda r: r["forecast_orders"] * city_econ[r["city"]]["cm_pre_blended"], axis=1)
    fut_grid["fixed_cost"] = fut_grid["city"].map(lambda c: n_stores_by_city[c] * 2300.0)
    fut_grid["forecast_cm_post_blended"] = fut_grid["forecast_cm_pre_blended"] - fut_grid["fixed_cost"]
    fut_grid["ctrl_rs25_cm_post"] = fut_grid.apply(
        lambda r: r["ctrl_rs25_orders"] * float(ss_ctrl.loc[r["city"], "ctrl_cm_pre_per_deliv_inr"]) - r["fixed_cost"], axis=1
    )
    fut_grid.to_csv(PROC / "bonus2_forecast_daily.csv", index=False)

    # Save aggregate daily joint-bootstrap intervals directly in history_and_forecast for exact UI/PDF plotting!
    hist_out = hist[["order_date_ist", "city", "delivered_orders", "gross_gmv", "cm_pre_total"]].copy()
    hist_out["kind"] = "Historical"
    for col in ("lo_80", "hi_80", "lo_95", "hi_95", "ctrl_rs25_orders", "ctrl_rs25_lo_80", "ctrl_rs25_hi_80"):
        hist_out[col] = np.nan

    fut_plot = fut_grid[[
        "order_date_ist", "city", "forecast_orders", "forecast_gmv_blended", "forecast_cm_pre_blended",
        "lo_80", "hi_80", "lo_95", "hi_95", "ctrl_rs25_orders", "ctrl_rs25_lo_80", "ctrl_rs25_hi_80",
    ]].copy()
    fut_plot.columns = [
        "order_date_ist", "city", "delivered_orders", "gross_gmv", "cm_pre_total",
        "lo_80", "hi_80", "lo_95", "hi_95", "ctrl_rs25_orders", "ctrl_rs25_lo_80", "ctrl_rs25_hi_80",
    ]
    fut_plot["kind"] = "Forecast"

    # Also append exact ALL 4 CITIES daily rows using joint total_sims quantiles (NOT linear city sums!)
    hist_tot = hist.groupby("order_date_ist", as_index=False)[["delivered_orders", "gross_gmv", "cm_pre_total"]].sum()
    hist_tot["city"] = "ALL 4 CITIES"
    hist_tot["kind"] = "Historical"
    for col in ("lo_80", "hi_80", "lo_95", "hi_95", "ctrl_rs25_orders", "ctrl_rs25_lo_80", "ctrl_rs25_hi_80"):
        hist_tot[col] = np.nan

    fut_tot_rows = []
    for di, dt in enumerate(fut_piv_idx):
        sub_d = fut_grid[fut_grid["order_date_ist"] == dt]
        fut_tot_rows.append({
            "order_date_ist": dt,
            "city": "ALL 4 CITIES",
            "delivered_orders": float(sub_d["forecast_orders"].sum()),
            "gross_gmv": float(sub_d["forecast_gmv_blended"].sum()),
            "cm_pre_total": float(sub_d["forecast_cm_pre_blended"].sum()),
            "lo_80": float(np.quantile(tot_sims[:, di], 0.10)),
            "hi_80": float(np.quantile(tot_sims[:, di], 0.90)),
            "lo_95": float(np.quantile(tot_sims[:, di], 0.025)),
            "hi_95": float(np.quantile(tot_sims[:, di], 0.975)),
            "ctrl_rs25_orders": float(sub_d["ctrl_rs25_orders"].sum()),
            "ctrl_rs25_lo_80": float(np.quantile(ctrl_tot_sims[:, di], 0.10)),
            "ctrl_rs25_hi_80": float(np.quantile(ctrl_tot_sims[:, di], 0.90)),
            "kind": "Forecast",
        })
    pd.concat([hist_out, fut_plot, hist_tot, pd.DataFrame(fut_tot_rows)], ignore_index=True).to_csv(
        PROC / "bonus2_history_and_forecast.csv", index=False
    )

    # Reconciled 4-week city summary (exact 28-day simulated totals per city AND for ALL 4 CITIES!)
    city_28_sims = city_sims.sum(axis=1)  # (N_SIM, n_cities)
    tot_28_sims = tot_sims.sum(axis=1)    # (N_SIM,)
    ctrl_city_28 = ctrl_city_sims.sum(axis=1)
    ctrl_tot_28 = ctrl_tot_sims.sum(axis=1)

    city_sum_rows = []
    for ci, city in enumerate(cities):
        sub_c = fut_grid[fut_grid["city"] == city]
        ns = n_stores_by_city[city]
        fc_tot = float(sub_c["forecast_orders"].sum())
        rs_tot = float(sub_c["ctrl_rs25_orders"].sum())
        city_sum_rows.append({
            "city": city,
            "forecast_orders_4wk": round(fc_tot, 1),
            "lo_80_4wk": round(float(np.quantile(city_28_sims[:, ci], 0.10)), 1),
            "hi_80_4wk": round(float(np.quantile(city_28_sims[:, ci], 0.90)), 1),
            "lo_95_4wk": round(float(np.quantile(city_28_sims[:, ci], 0.025)), 1),
            "hi_95_4wk": round(float(np.quantile(city_28_sims[:, ci], 0.975)), 1),
            "forecast_gmv_4wk": round(float(sub_c["forecast_gmv_blended"].sum()), 2),
            "forecast_cm_pre_blended_4wk": round(float(sub_c["forecast_cm_pre_blended"].sum()), 2),
            "fixed_cost_4wk": round(float(sub_c["fixed_cost"].sum()), 2),
            "forecast_cm_post_blended_4wk": round(float(sub_c["forecast_cm_post_blended"].sum()), 2),
            "ctrl_rs25_orders_4wk": round(rs_tot, 1),
            "ctrl_rs25_lo_80_4wk": round(float(np.quantile(ctrl_city_28[:, ci], 0.10)), 1),
            "ctrl_rs25_hi_80_4wk": round(float(np.quantile(ctrl_city_28[:, ci], 0.90)), 1),
            "ctrl_rs25_cm_post_4wk": round(float(sub_c["ctrl_rs25_cm_post"].sum()), 2),
            "orders_per_sn_blended": round(fc_tot / (ns * HORIZON_DAYS), 2),
            "orders_per_sn_rs25": round(rs_tot / (ns * HORIZON_DAYS), 2),
            "breakeven_rs25_per_sn": float(ss_ctrl.loc[city, "breakeven_deliv_per_store_night"]),
        })
    city_sum = pd.DataFrame(city_sum_rows)
    total_stores = sum(n_stores_by_city.values())
    naive_sum_lo80 = float(city_sum["lo_80_4wk"].sum())
    naive_sum_hi80 = float(city_sum["hi_80_4wk"].sum())
    joint_lo80 = float(np.quantile(tot_28_sims, 0.10))
    joint_hi80 = float(np.quantile(tot_28_sims, 0.90))
    tot_row = {
        "city": "ALL 4 CITIES",
        "forecast_orders_4wk": round(float(city_sum["forecast_orders_4wk"].sum()), 1),
        "lo_80_4wk": round(joint_lo80, 1),
        "hi_80_4wk": round(joint_hi80, 1),
        "lo_95_4wk": round(float(np.quantile(tot_28_sims, 0.025)), 1),
        "hi_95_4wk": round(float(np.quantile(tot_28_sims, 0.975)), 1),
        "forecast_gmv_4wk": round(float(city_sum["forecast_gmv_4wk"].sum()), 2),
        "forecast_cm_pre_blended_4wk": round(float(city_sum["forecast_cm_pre_blended_4wk"].sum()), 2),
        "fixed_cost_4wk": round(float(city_sum["fixed_cost_4wk"].sum()), 2),
        "forecast_cm_post_blended_4wk": round(float(city_sum["forecast_cm_post_blended_4wk"].sum()), 2),
        "ctrl_rs25_orders_4wk": round(float(city_sum["ctrl_rs25_orders_4wk"].sum()), 1),
        "ctrl_rs25_lo_80_4wk": round(float(np.quantile(ctrl_tot_28, 0.10)), 1),
        "ctrl_rs25_hi_80_4wk": round(float(np.quantile(ctrl_tot_28, 0.90)), 1),
        "ctrl_rs25_cm_post_4wk": round(float(city_sum["ctrl_rs25_cm_post_4wk"].sum()), 2),
        "orders_per_sn_blended": round(float(city_sum["forecast_orders_4wk"].sum()) / (total_stores * HORIZON_DAYS), 2),
        "orders_per_sn_rs25": round(float(city_sum["ctrl_rs25_orders_4wk"].sum()) / (total_stores * HORIZON_DAYS), 2),
        "breakeven_rs25_per_sn": float(ss_ctrl.loc["ALL 4 CITIES", "breakeven_deliv_per_store_night"]),
    }
    city_sum = pd.concat([city_sum, pd.DataFrame([tot_row])], ignore_index=True)
    city_sum.to_csv(PROC / "bonus2_forecast_summary.csv", index=False)

    summary = {
        "selected_model": winner_name,
        "selected_col": winner_col,
        "aggregate_best_model": agg_winner_name,
        "aggregate_best_col": agg_winner_col,
        "model_selection_note": (
            f"City-level forecasts use {winner_name} (lowest city-day WAPE {best_city_row['city_day_wape_pct']:.2f}%) "
            f"so reconciled cities sum exactly to total. At the aggregate all-city-day level alone, "
            f"{agg_winner_name} achieves the lowest total-day WAPE ({best_agg_row['total_day_wape_pct']:.2f}%)."
        ),
        "history_start": "2026-09-28",
        "history_end": "2026-11-22",
        "forecast_start": "2026-11-23",
        "forecast_end": str(future_dates[-1].date()),
        "backtest_origins_days": origins,
        "horizon_days": HORIZON_DAYS,
        "n_sim": N_SIM,
        "seed": SEED,
        "interval_method": "Circular 7-day vector block bootstrap of rolling-origin 4-city residuals (28 overlapping blocks, 4,000 draws; preserves cross-city & within-week correlation).",
        "aggregate_80_interval_joint": [round(joint_lo80, 1), round(joint_hi80, 1)],
        "aggregate_80_interval_naive_sum": [round(naive_sum_lo80, 1), round(naive_sum_hi80, 1)],
        "residual_corr_matrix": corr_mat.to_dict(),
        "ctrl_rs25_profile_note": "Conditional ₹25 projection applies each city's normalized W5–W8 control-arm weekday multipliers plus 7-day joint residual block-bootstrap intervals.",
        "conditional_warning": "Blended forecast reflects historical 50/50 free/paid mix. ₹25 scenario uses W5-W8 control-group steady-state rate & weekday profile; NOT a causal elasticity curve for untested fees.",
    }
    (PROC / "bonus2_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    print("=== Bonus 2: Rolling-Origin Backtest Comparison ===")
    print(comp_df[["model", "city_day_mae", "city_day_wape_pct", "total_day_wape_pct", "is_selected", "is_selected_aggregate"]].to_string(index=False))
    print(f"\nCity model: {winner_name} | Aggregate best: {agg_winner_name}")
    print(f"Aggregate 4-wk 80% PI: Joint [{joint_lo80:,.1f}, {joint_hi80:,.1f}] vs old naive sum [{naive_sum_lo80:,.1f}, {naive_sum_hi80:,.1f}]")
    print("\n=== Bonus 2: 4-Week City Forecast Summary ===")
    print(city_sum[["city", "forecast_orders_4wk", "lo_80_4wk", "hi_80_4wk", "ctrl_rs25_orders_4wk", "ctrl_rs25_lo_80_4wk", "ctrl_rs25_hi_80_4wk"]].to_string(index=False))
    return summary


if __name__ == "__main__":
    run_forecast()
