"""Forecast the nights by prefecture for the next 12 months.

Usage: python src/make_regional_forecast.py   (after make_forecast.py)

Outputs (data/processed):
    regional_forecast.csv  group, prefecture, date, nights, low, high (80% interval), share, size
    regional_scores.csv    average error by method, group and size of prefecture

Nights are on the scale of the survey until 2025 (hotels with 10 employees or
more). The survey changed in January 2026, so the last usable month is
December 2025, and the delay grows by one month with each new forecast. The
backtest reproduces it: without it, the error would look smaller than it is.
"""

import numpy as np
import pandas as pd

import data
import evaluate as ev
import models
import regional as rg
from config import FORECAST_FILE, FORECAST_GROUPS, REGIONAL_FORECAST_FILE, REGIONAL_SCORES_FILE
from make_forecast import COLUMNS, MEMBERS, MODEL_NAME, build_training_table

DELAY_MONTHS = 10  # from the last usable month of the survey to the origin, in notebook 04
YEARS = 1  # the last year alone splits better than 2 or 3 years: see notebook 04
METHODS = {"model": f"{MODEL_NAME} + split by prefecture", "reference": "Last known year"}


def measure_delay(nights: pd.DataFrame, arrivals: pd.DataFrame) -> int:
    """Months between the last usable month of the survey and the last month of arrivals."""
    nights_end, arrivals_end = nights.index.max(), arrivals.index.max()
    return 12 * (arrivals_end.year - nights_end.year) + arrivals_end.month - nights_end.month


def backtest_regions(delay: int = DELAY_MONTHS, years: int = YEARS) -> pd.DataFrame:
    """Forecast 12 months by prefecture from past dates, next to reality."""
    nights = rg.load_nights()
    arrivals = data.load_arrivals()[MEMBERS]
    table = build_training_table()
    results = []
    for origin in ev.get_validation_origins():
        last_month = origin - pd.DateOffset(months=delay)
        if last_month < nights.index.min() + pd.DateOffset(months=11):
            continue  # the survey by country starts in 2015: 12 months must be known
        visitors = models.forecast_lightgbm(table, origin, COLUMNS)[MEMBERS]
        actual = rg.sum_countries(nights.loc[visitors.index], FORECAST_GROUPS)
        forecasts = {
            "model": rg.split_by_prefecture(visitors, rg.nights_per_visitor(nights, arrivals, last_month, years)),
            "reference": rg.repeat_last_year(nights, visitors.index, last_month),
        }
        forecasts = {key: rg.sum_countries(forecast, FORECAST_GROUPS) for key, forecast in forecasts.items()}
        size = rg.sort_by_size(forecasts["reference"])  # known at the origin
        for key, forecast in forecasts.items():
            result = rg.compare_with_reality(forecast, actual)
            result = result.merge(size.reset_index(), on=["group", "prefecture"])
            results.append(result.assign(method=METHODS[key], origin=origin))
    return pd.concat(results, ignore_index=True)


def learn_interval(checks: pd.DataFrame, level: float = 0.8) -> pd.Series:
    """Factor of the interval by group and size of prefecture, from past errors."""
    valid = checks[(checks["forecast"] > 0) & (checks["actual"] > 0)]
    log_error = np.log(valid["actual"] / valid["forecast"]).abs()
    return np.exp(log_error.groupby([valid["group"], valid["size"]]).quantile(level)).rename("factor")


def make_regional_forecast() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Compute and save the forecast by prefecture and its past errors."""
    nights = rg.load_nights()
    arrivals = data.load_arrivals()[nights.columns.unique("country")]
    delay = measure_delay(nights, arrivals)
    print(f"Survey known until {nights.index.max():%Y-%m}, {delay} months before the last arrivals")
    checks = backtest_regions(delay)
    scores = rg.weighted_error(checks, ["method", "group", "size"]).rename("wape").reset_index()
    factor = learn_interval(checks[checks["method"] == METHODS["model"]])

    visitors = pd.read_csv(FORECAST_FILE, parse_dates=["date"]).pivot(index="date", columns="series", values="forecast")
    ratios = rg.nights_per_visitor(nights, arrivals, nights.index.max(), YEARS)
    wide = rg.sum_countries(rg.split_by_prefecture(visitors[list(arrivals)], ratios), FORECAST_GROUPS)

    forecast = wide.unstack().rename("nights").rename_axis(["group", "prefecture", "date"]).reset_index()
    size = rg.sort_by_size(rg.sum_countries(nights.iloc[-12:], FORECAST_GROUPS))
    forecast = forecast.merge(size.reset_index(), on=["group", "prefecture"])
    forecast = forecast.merge(factor.reset_index(), on=["group", "size"])
    forecast["low"] = forecast["nights"] / forecast["factor"]
    forecast["high"] = forecast["nights"] * forecast["factor"]
    forecast["share"] = 100 * forecast["nights"] / forecast.groupby(["group", "date"])["nights"].transform("sum")
    if forecast.isna().any().any():
        raise ValueError("Missing value in the regional forecast")

    numbers = ["nights", "low", "high"]
    forecast[numbers] = forecast[numbers].round(0).astype(int)
    forecast["share"] = forecast["share"].round(2)
    forecast = forecast[["group", "prefecture", "date", *numbers, "share", "size"]]
    forecast.to_csv(REGIONAL_FORECAST_FILE, index=False)
    scores.round(2).to_csv(REGIONAL_SCORES_FILE, index=False)
    print(f"{len(forecast):,} rows, {forecast['date'].min():%Y-%m} to {forecast['date'].max():%Y-%m}")
    print(rg.weighted_error(checks, ["method", "group"]).unstack().round(1).to_string())
    print(factor.unstack().round(2).to_string())
    return forecast, scores


if __name__ == "__main__":
    make_regional_forecast()
