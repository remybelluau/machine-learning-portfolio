"""Forecasting models, from the simplest to the most complex.

Every function takes an `origin` (the last known month) and returns the next
12 months: one row per month, one column per series. Nothing after the origin
is used, except the calendar, which is known in advance.
"""

import warnings

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.compose import make_column_transformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from statsmodels.tools.sm_exceptions import ConvergenceWarning
from statsmodels.tsa.statespace.sarimax import SARIMAX

from config import HOLIDAYS_CLEAN_FILE, HORIZON, RANDOM_STATE
from features import hide_covid

# Cautious settings: few months of data, so small trees and large leaves.
# They were fixed in advance, not tuned on the validation results.
LIGHTGBM_PARAMS = {
    "objective": "regression_l1",
    "n_estimators": 300,
    "learning_rate": 0.03,
    "num_leaves": 8,
    "min_child_samples": 60,
    "subsample": 0.8,
    "subsample_freq": 1,
    "colsample_bytree": 0.8,
    "deterministic": True,
    "force_row_wise": True,
    "n_jobs": 4,
    "verbose": -1,
}


def get_future_dates(origin: pd.Timestamp) -> pd.DatetimeIndex:
    """The 12 months after the origin."""
    return pd.date_range(origin + pd.DateOffset(months=1), periods=HORIZON, freq="MS")


def forecast_naive(arrivals: pd.DataFrame, origin: pd.Timestamp) -> pd.DataFrame:
    """Same month of the previous year."""
    last_year = arrivals.loc[:origin].iloc[-HORIZON:]
    return last_year.set_axis(get_future_dates(origin)).astype(float)


def load_easter_days() -> pd.Series:
    """Easter days per month (the same for every country)."""
    holidays = pd.read_csv(HOLIDAYS_CLEAN_FILE, parse_dates=["date"])
    return holidays.groupby("date")["easter_days"].first().asfreq("MS")


def fit_sarima(series: pd.Series, origin: pd.Timestamp, use_easter: bool, start: str | None = None):
    """Forecast one series with SARIMA(0,1,1)(0,1,1)12 on the logarithm.

    This "airline model" has only two parameters besides the noise. The hidden
    COVID months are missing values, which the Kalman filter can handle.
    """
    known = np.log(hide_covid(series.to_frame()).iloc[:, 0].loc[start:origin])
    future = get_future_dates(origin)
    easter = load_easter_days().to_frame() if use_easter else None
    model = SARIMAX(
        known,
        exog=easter.loc[known.index] if use_easter else None,
        order=(0, 1, 1),
        seasonal_order=(0, 1, 1, 12),
    )
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", ConvergenceWarning)
        warnings.simplefilter("ignore", UserWarning)  # starting values
        result = model.fit(disp=False, maxiter=200)
    return result.get_forecast(HORIZON, exog=easter.loc[future] if use_easter else None)


def forecast_sarima(
    arrivals: pd.DataFrame, origin: pd.Timestamp, use_easter: bool = False, start: str | None = None
) -> pd.DataFrame:
    """SARIMA forecast of each column."""
    return pd.DataFrame(
        {name: np.exp(fit_sarima(arrivals[name], origin, use_easter, start).predicted_mean) for name in arrivals}
    )


def split_features(features: pd.DataFrame, origin: pd.Timestamp, start: str | None = None):
    """Rows used for training, and the 12 months to forecast.

    A row can be used for training only if its result was known at the origin.
    """
    train = features[(features["date"] <= origin) & features["target"].notna()]
    if start is not None:
        train = train[train["date"] >= start]
    return train, features[features["origin"] == origin]


def apply_growth(future: pd.DataFrame, growth: np.ndarray) -> pd.DataFrame:
    """The models predict a growth: apply it to the same month of last year."""
    arrivals = np.exp(future["log_lag_12"] + growth)
    wide = future.assign(forecast=arrivals).pivot(index="date", columns="country", values="forecast")
    return wide.rename_axis(columns=None).rename(columns=str)


def forecast_linear(
    features: pd.DataFrame, origin: pd.Timestamp, columns: list[str], start: str | None = None
) -> pd.DataFrame:
    """Linear regression on the same table as LightGBM.

    predicted growth = constant + coefficient 1 x feature 1 + coefficient 2 x feature 2...
    It cannot read empty cells (months hidden by COVID): they take the median.
    """
    train, future = split_features(features, origin, start)
    labels = ["country", "month"]  # month 12 is not "twelve times" month 1
    numbers = ["horizon", *(name for name in columns if name not in labels)]
    model = make_pipeline(
        make_column_transformer(
            (make_pipeline(SimpleImputer(strategy="median"), StandardScaler()), numbers),
            (OneHotEncoder(drop="first"), labels),
        ),
        LinearRegression(),
    )
    model.fit(train, train["target"])
    return apply_growth(future, model.predict(future))


def forecast_lightgbm(
    features: pd.DataFrame,
    origin: pd.Timestamp,
    columns: list[str],
    start: str | None = None,
    seed: int = RANDOM_STATE,
) -> pd.DataFrame:
    """One LightGBM model for all countries, trained on the table of features.py."""
    inputs = ["country", "horizon", *columns]
    table = features.assign(country=features["country"].astype("category"))
    train, future = split_features(table, origin, start)
    model = lgb.LGBMRegressor(**LIGHTGBM_PARAMS, random_state=seed)
    model.fit(train[inputs], train["target"])
    return apply_growth(future, model.predict(future[inputs]))
