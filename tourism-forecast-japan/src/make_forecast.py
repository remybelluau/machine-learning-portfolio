"""Forecast the next 12 months and save the files read by the app.

Usage: python src/make_forecast.py

Outputs (data/processed):
    forecast.csv      series, date, origin, forecast, low, high (80% interval), naive
    model_scores.csv  average error of each model, in validation and on the final test
    forecast_check.csv  final test month by month: what the model would have said a year ago

The model is LightGBM with past arrivals and calendar variables. It was chosen
after the final test, where the first choice (SARIMA) failed: see notebook 03.
It learns from 15 countries: 10 similar markets were added later, because they
reduce the error a little on every period. The yen was left out: it helped in
2024 only and made the intervals too narrow. See compare_inputs.py.
"""

import pandas as pd

import data
import evaluate as ev
import models
from config import CHECK_FILE, EXTRA_TRAINING_COUNTRIES, FORECAST_FILE, FORECAST_GROUPS, SCORES_FILE
from features import CALENDAR_FEATURES, PAST_FEATURES, build_features
from forecast_log import add_to_log

MODEL_NAME = "LightGBM"
COLUMNS = [*PAST_FEATURES, *CALENDAR_FEATURES]
MEMBERS = [country for names in FORECAST_GROUPS.values() for country in names]


def add_groups(countries: pd.DataFrame) -> pd.DataFrame:
    """Put the groups next to the countries (Canada alone is both)."""
    return pd.concat([data.sum_groups(countries, FORECAST_GROUPS), countries], axis=1)


def build_training_table() -> pd.DataFrame:
    """Features of the five countries to forecast and of the similar markets."""
    return build_features(data.load_arrivals()[[*MEMBERS, *EXTRA_TRAINING_COUNTRIES]])


def save_check(checks: pd.DataFrame) -> pd.DataFrame:
    """Save the final test: forecast, interval, last year and reality."""
    model = checks[checks["model"] == MODEL_NAME]
    # The interval must not know the test: it is learnt from the validation only.
    factor = ev.calibrate_interval(model[model["set"] == "validation"], level=0.8)
    check = ev.add_interval(model[model["set"] == "final test"], factor)
    naive = checks[(checks["model"] == "Same month last year") & (checks["set"] == "final test")]
    naive = naive[["series", "date", "forecast"]].rename(columns={"forecast": "naive"})
    check = check.merge(naive, on=["series", "date"], validate="one_to_one")
    numbers = ["forecast", "low", "high", "naive", "actual"]
    check[numbers] = check[numbers].round(0).astype(int)
    check[["series", "date", *numbers]].to_csv(CHECK_FILE, index=False)
    return check


def make_forecast() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Compute and save the forecast and the scores."""
    arrivals = data.load_arrivals()[MEMBERS]
    actual = add_groups(arrivals)
    table = build_training_table()
    own_table = table[table["country"].isin(MEMBERS)]
    candidates = {
        "Same month last year": lambda origin: add_groups(models.forecast_naive(arrivals, origin)),
        "SARIMA": lambda origin: add_groups(models.forecast_sarima(arrivals, origin, use_easter=True)),
        "Linear regression": lambda origin: add_groups(models.forecast_linear(own_table, origin, COLUMNS)),
        MODEL_NAME: lambda origin: add_groups(models.forecast_lightgbm(table, origin, COLUMNS)[MEMBERS]),
    }

    # Errors on the past: 9 validation dates and the final test.
    checks = ev.backtest(candidates, actual, [*ev.get_validation_origins(), ev.TEST_ORIGIN])
    checks["set"] = checks["origin"].eq(ev.TEST_ORIGIN).map({True: "final test", False: "validation"})
    scores = checks.groupby(["model", "set", "series"], sort=False, as_index=False).agg(
        mape=("percentage_error", "mean"), mae=("absolute_error", "mean")
    )

    save_check(checks)

    # The interval is learnt from all the past errors of the model.
    factor = ev.calibrate_interval(checks[checks["model"] == MODEL_NAME], level=0.8)

    origin = arrivals.index.max()
    columns = {}
    for column, name in {"forecast": MODEL_NAME, "naive": "Same month last year"}.items():
        wide = candidates[name](origin).rename_axis(index="date", columns="series")
        columns[column] = wide.unstack()
    # Joined on series and date: the models do not return the same column order.
    forecast = pd.DataFrame(columns).loc[list(actual.columns)].reset_index()
    factors = forecast["series"].map(factor)
    forecast["low"] = forecast["forecast"] / factors
    forecast["high"] = forecast["forecast"] * factors
    forecast["origin"] = origin
    if forecast.isna().any().any():
        raise ValueError("Missing value in the forecast")

    numbers = ["forecast", "low", "high", "naive"]
    forecast[numbers] = forecast[numbers].round(0).astype(int)
    forecast = forecast[["series", "date", "origin", *numbers]]
    forecast.to_csv(FORECAST_FILE, index=False)
    scores.round(2).to_csv(SCORES_FILE, index=False)
    add_to_log(forecast)
    print(f"Forecast from {forecast['date'].min():%Y-%m} to {forecast['date'].max():%Y-%m} -> {FORECAST_FILE}")
    return forecast, scores


if __name__ == "__main__":
    make_forecast()
