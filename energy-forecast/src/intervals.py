"""Intervals around the forecast of the demand, at 80% and 95%. Do they contain the truth as often as promised?

    python src/intervals.py

Three methods are compared:
- past errors: the same width above and below, taken from the last 90 known days of errors, for each half-hour;
- quantiles: LightGBM learns the low and the high limit directly, so difficult days can have a wider interval;
- corrected quantiles: the same limits, moved according to their misses of the last 90 known days.

Rule written before seeing any result: a method must first keep its promise within 3 points, at 80% and at 95%. Among
those, the lowest interval score wins (narrow, and rarely missed). If the difference is not clear, the simplest wins.
"""
import sys
from concurrent.futures import ProcessPoolExecutor

import lightgbm as lgb
import numpy as np
import pandas as pd

from compare_models import OUT, WORKERS, compare, daily_errors, interval, read_inputs
from days import is_off
from features import without_ideas
from models import TREES, Linear, Trees
from score_rules import FIRST, LAST, SEASONS
from validate import DAY, folds

LEVELS = (80, 95)
MEMORY = 90                  # days of past errors
WARM_UP = "2024-09-01"       # first errors, so that the first scored day already has 90 known days behind it
METHODS = ["past errors", "quantiles", "corrected quantiles"]


def limits_of(level: int) -> tuple[float, float]:
    outside = (1 - level / 100) / 2
    return outside, 1 - outside


def forecast_month(job) -> pd.DataFrame:
    """The forecast and the limits learned by LightGBM, from a model trained before the month. See `validate.folds`."""
    x, y, (last_training_day, start, end) = job
    past, month = x.index < last_training_day + DAY, (x.index >= start) & (x.index < end + DAY)
    linear = Linear().fit(x[past], y[past])
    left, base = y[past] - linear.predict(x[past]), linear.predict(x[month])
    result = pd.DataFrame({"forecast": base + Trees().fit(x[past], left).predict(x[month])})
    for level in LEVELS:
        for side, quantile in zip(("low", "high"), limits_of(level)):
            model = lgb.LGBMRegressor(**TREES, objective="quantile", alpha=quantile).fit(x[past], left)
            result[f"{side}_{level}"] = base + model.predict(x[month])
    return result


def by_day(series: pd.Series) -> pd.DataFrame:
    """One line per day, one column per half-hour."""
    return pd.DataFrame(series.to_numpy().reshape(-1, 48), series.index[::48].normalize())


def known_quantile(misses: pd.DataFrame, day: pd.Timestamp, level: int) -> np.ndarray:
    """For each half-hour, the size of miss that was not exceeded `level`% of the time in the last known days.

    At 9:00 the day before, the last complete day is two days before the day to forecast.
    """
    known = misses.loc[day - (MEMORY + 1) * DAY:day - 2 * DAY]
    if len(known) < MEMORY:
        raise ValueError(f"Only {len(known)} days of errors are known for {day:%Y-%m-%d}.")
    rank = int(np.ceil((len(known) + 1) * level / 100))  # one more than the days seen: the new day counts too
    return np.sort(known.to_numpy(), axis=0)[min(rank, len(known)) - 1]


def make_intervals(table: pd.DataFrame, y: pd.Series, first: str, last: str) -> pd.DataFrame:
    """`table`: result of `forecast_month` for all months. One line per half-hour, method and level."""
    truth, forecast, parts = by_day(y), by_day(table["forecast"]), []
    for level in LEVELS:
        low, high = by_day(table[f"low_{level}"]), by_day(table[f"high_{level}"])
        low, high = np.minimum(low, high), np.maximum(low, high)  # learned separately, they could cross
        errors = (truth - forecast).abs()
        misses = np.maximum(low - truth, truth - high)            # below zero: the truth was inside
        for day in pd.date_range(first, last):
            width, shift = known_quantile(errors, day, level), known_quantile(misses, day, level)
            f, l, h = (part.loc[day].to_numpy() for part in (forecast, low, high))
            middle = (l + h) / 2
            for method, (a, b) in zip(METHODS, [(f - width, f + width), (l, h),
                                                (np.minimum(l - shift, middle), np.maximum(h + shift, middle))]):
                parts.append(pd.DataFrame({"start": pd.date_range(day, periods=48, freq="30min"), "method": method,
                                           "level": level, "low": a, "high": b}))
    return pd.concat(parts, ignore_index=True)


def score(limits: pd.DataFrame, y: pd.Series) -> pd.DataFrame:
    """Interval score (Gneiting and Raftery, 2007): the width, plus a penalty for each miss, larger at 95% than at 80%."""
    truth = y.reindex(limits["start"]).to_numpy()
    miss = np.maximum(limits["low"] - truth, 0) + np.maximum(truth - limits["high"], 0)
    return limits.assign(inside=(miss == 0) * 100.0, width=limits["high"] - limits["low"],
                         score=limits["high"] - limits["low"] + 2 / (1 - limits["level"] / 100) * miss)


def day_group(day: pd.Timestamp) -> str:
    if not is_off(day):
        return "working day"
    return "weekend" if day.day_of_week >= 5 else "day off, Monday to Friday"


def summarise(scored: pd.DataFrame) -> pd.DataFrame:
    """Share of half-hours inside, with a 95% interval on whole weeks when the group has enough consecutive days."""
    days = scored["start"].dt.normalize()
    unique = days.unique()
    groupings = {"all": pd.Series("all days", scored.index), "season": days.map({d: SEASONS[d.month] for d in unique}),
                 "day": days.map({d: day_group(d) for d in unique}),
                 "hour": (scored["start"].dt.hour // 6).map(lambda q: f"{6 * q:02d}:00 to {6 * q + 6:02d}:00")}
    rows = []
    for kind, group in groupings.items():
        for (level, method, name), part in scored.groupby(["level", "method", group], sort=False):
            daily = part.groupby(part["start"].dt.normalize())["inside"].mean()
            low, high = interval(daily.to_numpy()) if kind in ("all", "hour") else (np.nan, np.nan)
            rows.append({"level": level, "method": method, "kind": kind, "group": name, "days": len(daily),
                         "inside_pct": part["inside"].mean(), "low_95": low, "high_95": high,
                         "whole_days_inside_pct": (daily == 100).mean() * 100 if kind != "hour" else np.nan,
                         "width_mw": part["width"].mean(), "score_mw": part["score"].mean()})
    return pd.DataFrame(rows)


def main() -> int:
    x, y = read_inputs()
    x = without_ideas(x)
    with ProcessPoolExecutor(WORKERS) as pool:
        table = pd.concat(pool.map(forecast_month, [(x, y, fold) for fold in folds(WARM_UP, LAST)]))
    y = y.reindex(table.index)
    limits = make_intervals(table, y, FIRST, LAST)
    raw = OUT.parent / "raw"
    table.to_pickle(raw / "current_forecasts.pkl")
    limits.to_pickle(raw / "intervals.pkl")

    errors = daily_errors(table.loc[FIRST:, "forecast"], y, "current model")
    errors.to_csv(OUT / "current_model_daily_errors.csv", index=False, float_format="%.2f")
    scored = score(limits, y)
    summary = summarise(scored)
    summary.round(1).to_csv(OUT / "intervals_score.csv", index=False)
    daily = scored.groupby(["level", "method", scored["start"].dt.normalize().rename("day")], sort=False)["score"].mean()
    pairs = [("quantiles", "past errors"), ("corrected quantiles", "past errors"), ("corrected quantiles", "quantiles")]
    gains = []
    for level in LEVELS:
        part = daily[level].reset_index().rename(columns={"method": "rule", "score": "mae_mw"})
        gains.append(compare(part, pairs).assign(level=level))
    gains = pd.concat(gains).rename(columns={"model": "method"}).drop(columns="days_better_pct")
    gains.round(1).to_csv(OUT / "intervals_gain.csv", index=False)
    print(errors[["mae_mw", "mape_pct", "peak_error_mw", "peak_time_error_h"]].mean().round(2).to_string())
    print(summary.round(1).to_string(), "\n", gains.round(1).to_string())
    return 0


if __name__ == "__main__":
    sys.exit(main())
