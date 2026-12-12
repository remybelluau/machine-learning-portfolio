"""Compare models on past periods (time series cross-validation)."""

from collections.abc import Callable

import numpy as np
import pandas as pd

from config import HORIZON

# The last 12 months are the final test: they are used once, at the very end.
TEST_ORIGIN = pd.Timestamp("2025-10-01")

# Origins used to compare the models. The 12 months that follow each of them
# never overlap the closed borders or the final test.
VALIDATION_ORIGINS = {
    "before COVID": pd.to_datetime(["2014-12-01", "2015-12-01", "2016-12-01", "2017-12-01", "2018-12-01"]),
    "after COVID": pd.to_datetime(["2023-12-01", "2024-04-01", "2024-07-01", "2024-10-01"]),
}


def get_validation_origins() -> list[pd.Timestamp]:
    """All the validation origins, after checking that the test stays unseen."""
    origins = [origin for group in VALIDATION_ORIGINS.values() for origin in group]
    if max(origins) + pd.DateOffset(months=HORIZON) > TEST_ORIGIN:
        raise ValueError("A validation period overlaps the final test")
    return origins


def backtest(
    models: dict[str, Callable[[pd.Timestamp], pd.DataFrame]],
    actual: pd.DataFrame,
    origins: list[pd.Timestamp],
) -> pd.DataFrame:
    """Forecast 12 months from each origin and put the result next to reality.

    `actual` holds the series to evaluate; a model may return more columns.
    """
    tables = []
    for name, forecast in models.items():
        for origin in origins:
            predicted = forecast(origin)[actual.columns].rename_axis("date")
            table = predicted.melt(ignore_index=False, var_name="series", value_name="forecast").reset_index()
            real = actual.rename_axis("date").melt(ignore_index=False, var_name="series", value_name="actual")
            table = table.merge(real.reset_index(), on=["date", "series"], how="left")
            tables.append(table.assign(model=name, origin=origin))
    result = pd.concat(tables, ignore_index=True)
    if result[["forecast", "actual"]].isna().any().any():
        raise ValueError("Missing forecast or actual value")
    result["error"] = result["forecast"] - result["actual"]
    result["absolute_error"] = result["error"].abs()
    result["percentage_error"] = 100 * result["absolute_error"] / result["actual"]
    result["period"] = result["origin"].map(
        {origin: period for period, dates in VALIDATION_ORIGINS.items() for origin in dates}
    )
    return result


def summarise(result: pd.DataFrame, by: str | list[str], metric: str = "percentage_error") -> pd.DataFrame:
    """Average error, one row per model and one column per value of `by`."""
    return result.pivot_table(index="model", columns=by, values=metric, aggfunc="mean", sort=False)


def calibrate_interval(validation: pd.DataFrame, level: float = 0.8) -> pd.Series:
    """Width of the interval of each series, learnt from past errors of one model.

    Returns a factor: the interval goes from forecast / factor to
    forecast * factor. It would have held `level` of the validation months.
    """
    log_error = np.log(validation["actual"] / validation["forecast"]).abs()
    return np.exp(log_error.groupby(validation["series"], sort=False).quantile(level)).rename("factor")


def add_interval(result: pd.DataFrame, factor: pd.Series) -> pd.DataFrame:
    """Add the columns low, high and inside (is the actual value in the interval?)."""
    factors = result["series"].map(factor)
    low, high = result["forecast"] / factors, result["forecast"] * factors
    return result.assign(low=low, high=high, inside=result["actual"].between(low, high))
