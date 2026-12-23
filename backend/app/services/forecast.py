"""Monthly revenue forecast with Holt-Winters exponential smoothing.

* With 24+ months of history: additive trend + 12-month seasonality.
* With 6-23 months: trend only (no reliable seasonality yet).
* Fewer than 6 months: no forecast (the API says why).

Accuracy is measured honestly with a hold-out backtest: the model is fitted
on all but the last ``holdout`` months and scored on them (MAPE). The
prediction interval comes from the spread of in-sample residuals.
"""
from __future__ import annotations

import warnings

import numpy as np
import pandas as pd
from statsmodels.tsa.holtwinters import ExponentialSmoothing

MIN_MONTHS = 6


def _fit(series: pd.Series):
    seasonal = 12 if len(series) >= 24 else None
    model = ExponentialSmoothing(series, trend="add", damped_trend=True,
                                 seasonal="add" if seasonal else None, seasonal_periods=seasonal,
                                 initialization_method="estimated")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return model.fit(optimized=True), seasonal


def monthly_series(lines: pd.DataFrame) -> pd.Series:
    """Revenue per complete month (a partial last month would look like a drop)."""
    s = lines.set_index("order_date")["revenue"].resample("MS").sum()
    if s.empty:
        return s
    last_day = lines["order_date"].max()
    if (last_day + pd.Timedelta(days=1)).month == last_day.month:  # month not finished
        s = s.iloc[:-1]
    return s.asfreq("MS").fillna(0.0)


def forecast(lines: pd.DataFrame, horizon: int = 6, holdout: int = 3) -> dict:
    s = monthly_series(lines) if not lines.empty else pd.Series(dtype=float)
    if len(s) < MIN_MONTHS:
        return {"ok": False, "reason": f"Need at least {MIN_MONTHS} complete months of sales; found {len(s)}."}

    backtest = None
    if len(s) >= MIN_MONTHS + holdout:
        fit_bt, _ = _fit(s.iloc[:-holdout])
        pred = fit_bt.forecast(holdout)
        actual = s.iloc[-holdout:]
        mape = float(np.mean(np.abs((actual.values - pred.values) / np.where(actual.values == 0, np.nan, actual.values))))
        backtest = {"months": holdout, "mape": mape,
                    "points": [{"month": d.date().isoformat(), "actual": float(a), "predicted": float(p)}
                               for d, a, p in zip(actual.index, actual.values, pred.values, strict=True)]}

    fit, seasonal = _fit(s)
    pred = fit.forecast(horizon).clip(lower=0)
    resid_sd = float(np.std(s.values - fit.fittedvalues.values, ddof=1))
    steps = np.arange(1, horizon + 1)
    band = 1.96 * resid_sd * np.sqrt(steps)  # widens with the horizon
    return {
        "ok": True,
        "method": "Holt-Winters (additive trend" + (", 12-month seasonality)" if seasonal else ", no seasonality: < 24 months)"),
        "history": [{"month": d.date().isoformat(), "revenue": float(v)} for d, v in s.items()],
        "forecast": [{"month": d.date().isoformat(), "revenue": float(v), "low": float(max(v - b, 0)), "high": float(v + b)}
                     for d, v, b in zip(pred.index, pred.values, band, strict=True)],
        "backtest": backtest,
        "next_quarter_total": float(pred.iloc[:3].sum()),
    }
