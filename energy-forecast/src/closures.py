"""Third version of the demand model: how much companies close around Obon and New Year, learned on 2016 to 2023.

    python src/closures.py      # after src/history.py

The demand of every day is first divided by the expected effect of its date, for the past values used as inputs and for
the training days. The model then learns ordinary days only. Its forecast is multiplied by the effect of the day forecast.
The effect depends only on the date and on older years: nothing from the scored year is used.

Rule written before seeing any result: the correction, already checked on the past years in `history.py`, is kept only
if it also reduces the error on the dates it touches in the scored year, and does not increase the error of the whole year.
"""
import sys
from concurrent.futures import ProcessPoolExecutor
from functools import cache

import numpy as np
import pandas as pd

import tepco
import weather
from compare_models import BEST, LAST_DEVELOPMENT_DAY, MEASURES, OUT, PROJECT, WORKERS, daily_errors, interval, read_inputs
from days import is_off
from features import build_many, without_ideas
from models import MODELS
from score_rules import FIRST
from validate import folds, forecast_month

FILE = OUT / "closure_effects.csv"


@cache
def effects() -> dict:
    table = pd.read_csv(FILE)
    return {(date, off): 1 + gap / 100 for date, off, gap in zip(table["date"], table["off"], table["gap_pct"])}


@cache
def effect(day: pd.Timestamp) -> float:
    """1 on an ordinary day, 0.9 when 10% less demand is expected than on the same kind of day."""
    return effects().get((day.strftime("%m-%d"), is_off(day)), 1.0)


def effect_of(index: pd.DatetimeIndex) -> np.ndarray:
    return np.array([effect(day) for day in index.normalize()])


def corrected_inputs() -> tuple[pd.DataFrame, pd.Series]:
    """Same inputs as before, built from a demand without the effect of the closures."""
    table = tepco.load(PROJECT / "data" / "raw" / "tepco").loc[:LAST_DEVELOPMENT_DAY]
    table["demand"] = table["demand"] / effect_of(table.index)
    forecasts = weather.load(PROJECT / "data" / "raw" / "weather")
    x = without_ideas(build_many(pd.date_range(weather.FIRST_DAY, LAST_DEVELOPMENT_DAY), table, forecasts))
    if x.isna().any().any():
        raise SystemExit("Some inputs are empty.")
    return x, table["demand"].reindex(x.index)


def one_month(job) -> pd.Series:
    x, y, fold = job
    return forecast_month(MODELS[BEST], x, y, fold)


def main() -> int:
    _, y = read_inputs()
    x, corrected = corrected_inputs()
    with ProcessPoolExecutor(WORKERS) as pool:
        ordinary = pd.concat(pool.map(one_month, [(x, corrected, fold) for fold in folds()]))
    raw = PROJECT / "data" / "raw"
    forecasts = {"second version": pd.read_pickle(raw / "current_forecasts.pkl")["forecast"].loc[FIRST:],
                 "with closures": ordinary * effect_of(ordinary.index)}
    pd.DataFrame(forecasts).to_pickle(raw / "closures_forecasts.pkl")
    errors = pd.concat([daily_errors(forecast, y, name) for name, forecast in forecasts.items()])
    touched = errors["day"].map(lambda day: effect(day) != 1)
    errors["dates"] = np.where(touched, "around the breaks", "other days")
    errors.to_csv(OUT / "closures_daily_errors.csv", index=False, float_format="%.2f")

    rows = []
    for name, part in [("all days", errors), *errors.groupby("dates")]:
        score = part.groupby("rule")[MEASURES[:2]].mean()
        gain = part.pivot(index="day", columns="rule", values="mae_mw")
        gain = (gain["second version"] - gain["with closures"]).to_numpy()
        low, high = interval(gain)
        rows.append({"dates": name, "days": len(gain), "second_version_mw": score.loc["second version", "mae_mw"],
                     "with_closures_mw": score.loc["with closures", "mae_mw"], "gain_mw": gain.mean(), "low_95": low, "high_95": high,
                     "second_version_pct": score.loc["second version", "mape_pct"], "with_closures_pct": score.loc["with closures", "mape_pct"]})
    result = pd.DataFrame(rows).round(2)
    result.to_csv(OUT / "closures_gain.csv", index=False)
    print(result.to_string())
    return 0


if __name__ == "__main__":
    sys.exit(main())
