"""Forecasting models. Each one takes the history of every series and returns
the next months, so that they can be compared on equal terms.

history: one row per month, one column per series, without gaps.
shocks: periods that disturbed every series (start, end).
"""

import warnings

import lightgbm as lgb
import numpy as np
import pandas as pd
from statsmodels.tools.sm_exceptions import ConvergenceWarning
from statsmodels.tsa.holtwinters import ExponentialSmoothing
from statsmodels.tsa.statespace.sarimax import SARIMAX

from config import RANDOM_STATE

SEASON = 12
# A plant stopped for a month (27 vehicles instead of 100,000) would dominate a
# model on logarithms: such months count as 10% of the usual level.
FLOOR = 0.10


def future_months(history: pd.DataFrame, horizon: int) -> pd.DatetimeIndex:
    return pd.date_range(history.index[-1], periods=horizon + 1, freq="MS")[1:]


def to_log(history: pd.DataFrame) -> pd.DataFrame:
    return np.log(history.clip(lower=FLOOR * history.median(), axis=1))


def shock_flag(months: pd.DatetimeIndex, shocks: pd.DataFrame) -> pd.Series:
    """1 for a month during a shock, 0 otherwise."""
    flag = pd.Series(0.0, index=months)
    for shock in shocks.itertuples():
        flag[(months >= shock.start) & (months <= shock.end)] = 1.0
    return flag


def seasonal_naive(history: pd.DataFrame, horizon: int, shocks: pd.DataFrame) -> pd.DataFrame:
    """Same month of the last known year. The method to beat."""
    last_year = history.iloc[-SEASON:]
    rows = [last_year.iloc[step % SEASON] for step in range(horizon)]
    return pd.DataFrame(np.array(rows, dtype=float), index=future_months(history, horizon), columns=history.columns)


def ets(history: pd.DataFrame, horizon: int, shocks: pd.DataFrame) -> pd.DataFrame:
    """Exponential smoothing: recent months weigh more. The trend fades out."""
    logs = to_log(history)
    result = {}
    for name in logs:
        model = ExponentialSmoothing(
            logs[name], trend="add", damped_trend=True, seasonal="add", seasonal_periods=SEASON,
            initialization_method="estimated",
        )
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", ConvergenceWarning)
            result[name] = np.exp(model.fit().forecast(horizon))
    return pd.DataFrame(result).set_axis(history.columns, axis=1)


def sarima(history: pd.DataFrame, horizon: int, shocks: pd.DataFrame) -> pd.DataFrame:
    """SARIMA (0,1,1)(0,1,1)12, the classic "airline" model.

    Adding the shocks as extra variables was tested on the selection period: the
    error went from 23% to 40%, so they are not used here.
    """
    logs = to_log(history)
    result = {}
    for name in logs:
        model = SARIMAX(logs[name], order=(0, 1, 1), seasonal_order=(0, 1, 1, SEASON))
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            result[name] = np.exp(model.fit(disp=False, maxiter=200).forecast(horizon))
    return pd.DataFrame(result).set_axis(history.columns, axis=1)


def _features(logs: pd.DataFrame, position: int, horizon: int, flag: pd.Series) -> pd.DataFrame:
    """What is known at month number `position`, for each series and horizon."""
    known = logs.iloc[: position + 1]
    level = known.iloc[-SEASON:].mean()
    tables = []
    for step in range(1, horizon + 1):
        # Last known value of the same calendar month
        same_month = known.iloc[position + step - SEASON * int(np.ceil(step / SEASON))]
        month = logs.index[position] + pd.DateOffset(months=step)
        table = pd.DataFrame({
            "series": range(len(logs.columns)),
            "step": step,
            "month": month.month,
            "same_month": same_month - level,
            "last_month": known.iloc[-1] - level,
            "last_3_months": known.iloc[-3:].mean() - level,
            "last_6_months": known.iloc[-6:].mean() - level,
            "growth": level - known.iloc[-2 * SEASON:-SEASON].mean(),
            "shock_now": flag.iloc[position],
            "level": level,
        })
        table["target_position"] = position + step
        tables.append(table)
    return pd.concat(tables)


def lightgbm(history: pd.DataFrame, horizon: int, shocks: pd.DataFrame) -> pd.DataFrame:
    """One gradient boosting model for all the series.

    It predicts the distance to the average of the last 12 months, so that
    small and large series can be learned together.
    """
    logs = to_log(history)
    flag = shock_flag(history.index, shocks)
    last = len(logs) - 1
    train = pd.concat([_features(logs, position, horizon, flag) for position in range(2 * SEASON - 1, last)])
    train = train[train["target_position"] <= last]
    target = logs.to_numpy()[train["target_position"], train["series"]] - train["level"]
    to_predict = _features(logs, last, horizon, flag)
    features = [column for column in train if column not in ("level", "target_position")]
    model = lgb.LGBMRegressor(
        n_estimators=300, learning_rate=0.03, num_leaves=15, min_child_samples=30, subsample=0.8, subsample_freq=1,
        colsample_bytree=0.8, objective="mae", random_state=RANDOM_STATE, deterministic=True, force_row_wise=True,
        n_jobs=1, verbose=-1,
    )
    model.fit(train[features], target, categorical_feature=["series"])
    values = np.exp(model.predict(to_predict[features]) + to_predict["level"].to_numpy())
    return pd.DataFrame(values.reshape(horizon, -1), index=future_months(history, horizon), columns=history.columns)


MODELS = {"Seasonal naive": seasonal_naive, "ETS": ets, "SARIMA": sarima, "LightGBM": lightgbm}
