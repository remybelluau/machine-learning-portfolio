"""Test the models on the past, as if we were there (rolling origin)."""

import numpy as np
import pandas as pd
from joblib import Parallel, delayed

from models import MODELS

HORIZON = 12
# The first block chooses the model, the second one measures its error. The last
# month forecast in the first block (October 2024) is known when the second one
# starts, so nothing from the test is used to choose.
SELECTION = pd.date_range("2022-10-01", "2023-10-01", freq="MS")
TEST = pd.date_range("2024-10-01", "2025-10-01", freq="MS")
AVERAGE = "Average of the three models"


def _one_origin(series: pd.DataFrame, origin: pd.Timestamp, shocks: pd.DataFrame, models: dict) -> pd.DataFrame:
    """Forecasts of every model with the data available at `origin`."""
    tables = []
    for name, model in models.items():
        forecast = model(series.loc[:origin], HORIZON, shocks).rename_axis("month")
        table = forecast.melt(ignore_index=False, var_name="series", value_name="forecast").reset_index()
        tables.append(table.assign(model=name, origin=origin))
    return pd.concat(tables)


def run(series: pd.DataFrame, shocks: pd.DataFrame, models: dict = MODELS,
        origins: pd.DatetimeIndex = SELECTION.append(TEST)) -> pd.DataFrame:
    """Forecast 12 months from each origin and put them next to the real figures."""
    tables = Parallel(n_jobs=-1)(delayed(_one_origin)(series, origin, shocks, models) for origin in origins)
    result = pd.concat(tables, ignore_index=True)
    actual = series.rename_axis("month").melt(ignore_index=False, var_name="series", value_name="actual").reset_index()
    result = result.merge(actual, on=["month", "series"], validate="many_to_one")
    result["step"] = (result["month"].dt.year - result["origin"].dt.year) * 12 + (
        result["month"].dt.month - result["origin"].dt.month)
    result["block"] = np.where(result["origin"].isin(TEST), "test", "selection")
    return result


def add_average(result: pd.DataFrame) -> pd.DataFrame:
    """Add the average of ETS, SARIMA and LightGBM, often more stable than each."""
    keys = [column for column in result if column not in ("model", "forecast")]
    three = result[result["model"] != "Seasonal naive"]
    average = three.groupby(keys, as_index=False)["forecast"].mean().assign(model=AVERAGE)
    return pd.concat([result, average], ignore_index=True)


def scores(result: pd.DataFrame, by: list[str]) -> pd.DataFrame:
    """MAE and MAPE by month, and error on the total of 12 months.

    MAPE is calculated for each series first, so that a small series counts as
    much as a large one.
    """
    table = result.assign(error=(result["forecast"] - result["actual"]).abs())
    table["percent"] = 100 * table["error"] / table["actual"]
    year = table.groupby(["model", "block", "series", "origin"])[["forecast", "actual"]].sum()
    year["percent_year"] = 100 * (year["forecast"] / year["actual"] - 1).abs()
    keys = ["model", "block", "series"]
    by_series = table.groupby(keys).agg(mae=("error", "mean"), mape=("percent", "mean"))
    by_series["error_12_months_pct"] = year.groupby(keys)["percent_year"].mean()
    return by_series.groupby(by).mean()


def forecast_model(name: str):
    """Function of a model, or of the average of the three models."""
    if name != AVERAGE:
        return MODELS[name]
    three = [model for label, model in MODELS.items() if label != "Seasonal naive"]
    return lambda *arguments: sum(model(*arguments) for model in three) / len(three)
