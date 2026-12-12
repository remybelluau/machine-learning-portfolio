"""Measure what each new input brings to the model.

Usage: python src/compare_inputs.py   (about 10 minutes)

Only information known on the day of the forecast is compared: the level of the
yen, and the past of 10 similar markets. Each version forecasts 12 months from
many past dates.

Output (data/processed/input_tests.csv): version, period, group, mape, months
    periods "2013 to 2018" and "2024"  used to choose the version
    period "recent"                    forecasts made from November 2024: they cover the final
                                       test, already seen, so they do not prove anything new
"""

import pandas as pd

import data
import models
from config import FORECAST_GROUPS, INPUT_TESTS_FILE
from features import CALENDAR_FEATURES, FX_LEVEL_FEATURES, PAST_FEATURES
from make_forecast import MEMBERS, build_training_table

ORIGINS = {
    "2013 to 2018": pd.date_range("2013-02-01", "2018-12-01", freq="2MS"),
    "2024": pd.date_range("2023-12-01", "2024-10-01", freq="MS"),
    "recent": pd.date_range("2024-11-01", "2026-09-01", freq="MS"),
}


def compare_inputs() -> pd.DataFrame:
    """Error of each version, by period and group."""
    actual = data.sum_groups(data.load_arrivals()[MEMBERS], FORECAST_GROUPS)
    # Closed borders are not normal travel: these months are not scored.
    actual = actual[~actual.index.to_series().between("2020-01-01", "2022-12-01")]
    table = build_training_table()
    own_table = table[table["country"].isin(MEMBERS)]
    base = [*PAST_FEATURES, *CALENDAR_FEATURES]
    versions = {
        "5 countries": (own_table, base),
        "5 countries + yen": (own_table, [*base, *FX_LEVEL_FEATURES]),
        "15 countries": (table, base),
        "15 countries + yen": (table, [*base, *FX_LEVEL_FEATURES]),
    }
    errors = []
    for version, (rows, columns) in versions.items():
        for period, origins in ORIGINS.items():
            for origin in origins:
                forecast = models.forecast_lightgbm(rows, origin, columns)[MEMBERS]
                forecast = data.sum_groups(forecast, FORECAST_GROUPS)
                known = forecast.index.intersection(actual.index)
                error = 100 * (forecast.loc[known] / actual.loc[known] - 1).abs()
                error = error.melt(var_name="group", value_name="error")
                errors.append(error.assign(version=version, period=period))
        print(version, "done")
    errors = pd.concat(errors, ignore_index=True)
    result = errors.groupby(["version", "period", "group"], sort=False)["error"].agg(mape="mean", months="size")
    result.round(2).reset_index().to_csv(INPUT_TESTS_FILE, index=False)
    print(result["mape"].groupby(["version", "period"], sort=False).mean().unstack().round(1).to_string())
    return result


if __name__ == "__main__":
    compare_inputs()
