"""The final test, run once. Its rules are in docs/test_final.md, written before the test year was opened.

    python src/final_test.py --rehearsal   # same code on the development year: it must give back the known scores
    python src/final_test.py               # the test year, December 2025 to November 2026. Refuses to run twice

Before the test: python src/collect_weather.py --final-test
"""
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

import intervals
import peak
import tepco
import tepco_hourly
import weather
from closures import effect, effect_of
from compare_models import MEASURES, OUT, PROJECT, WORKERS, compare, daily_errors, interval
from features import build_many, without_ideas
from known import known_at_nine
from models import MODELS, Linear, Trees
from rules import RULES
from score_rules import NO_WEATHER, SEASONS
from solar import INPUTS, rule_forecasts, sun_height
from validate import folds

MAIN, SECOND = "main model", "with closures"
RULE, SOLAR_RULE, METHOD = "last_similar_day", "average_of_last_week", "corrected quantiles"
PERIODS = {"rehearsal": ("2024-09-01", "2024-12-01", "2025-11-30"),  # first errors for the intervals, first and last day scored
           "test": ("2025-09-01", "2025-12-01", "2026-11-30")}
RAW = PROJECT / "data" / "raw"


def inputs(last: str) -> dict:
    """Inputs and demand, ordinary and without the effect of the closures, plus the solar output. Nothing after `last`."""
    table = tepco.load(RAW / "tepco").loc[:last]
    forecasts = weather.load(RAW / "weather")
    days = pd.date_range(weather.FIRST_DAY, last)
    ordinary = table.assign(demand=table["demand"] / effect_of(table.index))
    x, x_ordinary = (without_ideas(build_many(days, t, forecasts)) for t in (table, ordinary))
    y = table.loc[x.index, ["demand", "solar"]].assign(ordinary=ordinary["demand"].reindex(x.index))
    if x.isna().any().any() or x_ordinary.isna().any().any() or y.isna().any().any():
        raise SystemExit("Some inputs are empty.")
    return {"table": table, "x": x, "x_ordinary": x_ordinary, "y": y,
            "x_solar": x.assign(sun_height=sun_height(x.index))[INPUTS]}


def one_month(job) -> pd.DataFrame:
    """Every forecast of one month, by models trained before it."""
    data, fold = job
    last_training_day, start, end = fold
    x, y = data["x"], data["y"]
    past, month = x.index < last_training_day + pd.Timedelta(days=1), (x.index >= start) & (x.index < end + pd.Timedelta(days=1))
    demand = intervals.forecast_month((x, y["demand"], fold)).rename(columns={"forecast": MAIN})
    for name, model in (("linear", Linear), ("lightgbm", Trees)):
        demand[name] = model().fit(x[past], y["demand"][past]).predict(x[month])
    other = data["x_ordinary"]
    demand[SECOND] = MODELS["linear_then_lightgbm"]().fit(other[past], y["ordinary"][past]).predict(other[month])
    demand[SECOND] *= effect_of(demand.index)
    # As in solar.py: the linear model is kept, the limits are those learned around it.
    sun = intervals.forecast_month((data["x_solar"], y["solar"], fold)).drop(columns="forecast")
    sun["forecast"] = Linear().fit(data["x_solar"][past], y["solar"][past]).predict(data["x_solar"][month])
    return demand.join(sun.clip(lower=0).add_prefix("solar "))


def coverage(table: pd.DataFrame, y: pd.Series, first: str, last: str, daylight: bool) -> pd.DataFrame:
    limits = intervals.make_intervals(table, y[table.index], first, last)
    limits = limits[limits["method"] == METHOD].reset_index(drop=True)
    if daylight:
        limits[["low", "high"]] = limits[["low", "high"]].clip(lower=0)
        limits = limits[sun_height(pd.DatetimeIndex(limits["start"])) > 0].reset_index(drop=True)
    result = intervals.summarise(intervals.score(limits, y))
    return result[result["kind"].isin(["all", "season", "day"])].drop(columns="whole_days_inside_pct")


def score(data: dict, forecasts: pd.DataFrame, first: str, last: str) -> dict[str, pd.DataFrame]:
    y, days, results = data["y"], pd.date_range(first, last), {}
    # 1. Demand
    rules = [pd.DataFrame({name: rule(known_at_nine(day, data["table"], NO_WEATHER)) for name, rule in RULES.items()},
                          pd.date_range(day, periods=48, freq="30min")) for day in days]
    demand = forecasts.loc[first:last, [MAIN, SECOND, "linear", "lightgbm"]].join(pd.concat(rules))
    errors = pd.concat([daily_errors(demand[name], y["demand"], name) for name in demand])
    errors["dates"] = np.where(errors["day"].map(lambda day: effect(day) != 1), "around the breaks", "other days")
    results["daily_errors"] = errors
    groups = pd.concat([errors.assign(group=errors[column] if column else "all days") for column in (None, "season", "kind", "dates")])
    summary = groups.groupby(["group", "rule"], sort=False)[MEASURES].mean()
    summary.insert(0, "days", groups.groupby(["group", "rule"], sort=False).size())
    results["score"] = summary.reset_index()
    pairs = [(MAIN, RULE), (SECOND, MAIN), (MAIN, "linear"), (MAIN, "lightgbm")]
    gains = [compare(part, pairs).assign(dates=name) for name, part in
             [("all days", errors), *errors.groupby("dates")]]
    results["gain"] = pd.concat(gains)
    # 2. Intervals of the main model
    table = forecasts.rename(columns={MAIN: "forecast"})
    results["intervals"] = coverage(table, y["demand"], first, last, daylight=False)
    # 3. Very high peaks
    peaks = pd.concat([peak.daily_peak(tepco_hourly.load()), peak.daily_peak(data["table"]["demand"])])
    forecast = peak.daily_peak(forecasts[MAIN])
    chance = pd.DataFrame([peak.probabilities(day, forecast, peaks) for day in days], index=days)
    event = (peaks.reindex(days) > chance["level"]).to_numpy(float)
    gain = (chance["usual frequency"] - event) ** 2 - (chance["past errors"] - event) ** 2
    low, high = interval(gain.to_numpy())
    alert = (chance["past errors"] >= 0.3).to_numpy()
    results["peak"] = pd.DataFrame([{"events": int(event.sum()), "brier": ((chance["past errors"] - event) ** 2).mean(),
                                     "brier_usual_frequency": ((chance["usual frequency"] - event) ** 2).mean(), "gain": gain.mean(),
                                     "low_95": low, "high_95": high, "alerts_from_30_pct": int(alert.sum()),
                                     "events_caught": int(event[alert].sum()), "false_alerts": int((event[alert] == 0).sum())}])
    # 4. Solar output, in daylight
    sun = forecasts.loc[first:last, ["solar forecast"]].rename(columns={"solar forecast": "linear"})
    sun = sun.join(rule_forecasts(data["table"], days))
    light = sun_height(sun.index) > 0
    daily = sun.sub(y["solar"].reindex(sun.index), axis=0).abs()[light]
    daily = daily.groupby(daily.index.normalize()).mean().rename_axis("day")
    solar = compare(daily.reset_index().melt("day", var_name="rule", value_name="mae_mw"), [("linear", SOLAR_RULE)])
    results["solar"] = solar.assign(mae_mw=daily["linear"].mean(), rule_mae_mw=daily[SOLAR_RULE].mean())
    table = forecasts.filter(like="solar ").rename(columns=lambda name: name.removeprefix("solar "))
    results["solar_intervals"] = coverage(table, y["solar"], first, last, daylight=True)
    return results


def git(*command) -> str:
    return subprocess.run(["git", *command], cwd=PROJECT, capture_output=True, text=True, check=True).stdout.strip()


def main() -> int:
    name = "rehearsal" if "--rehearsal" in sys.argv else "test"
    warm_up, first, last = PERIODS[name]
    done = OUT / "final_test_run.csv"
    if name == "test":
        if done.exists():
            raise SystemExit("The final test has already been run. It is run once: see docs/test_final.md.")
        if git("status", "--porcelain", "--", "src", "docs"):
            raise SystemExit("Commit the code and the rules first: the test must be run with frozen files.")
    data = inputs(last)
    months = list(folds(warm_up, last))
    with ProcessPoolExecutor(WORKERS) as pool:
        parts = []
        for part in pool.map(one_month, ((data, fold) for fold in months), buffersize=WORKERS):
            parts.append(part)
            print(f"{part.index[0]:%Y-%m} done", flush=True)
    forecasts = pd.concat(parts)
    forecasts.to_pickle(RAW / f"final_{name}_forecasts.pkl")
    results = score(data, forecasts, first, last)
    for key, table in results.items():
        if name == "test":
            table.round(4 if key == "peak" else 2).to_csv(OUT / f"final_{key}.csv", index=False)
        if key != "daily_errors":
            print(f"\n{key}\n{table.round(4 if key == 'peak' else 1).to_string()}")
    if name == "test":
        pd.DataFrame([{"run_at": pd.Timestamp.now(tz="Asia/Tokyo").isoformat(timespec="seconds"),
                       "frozen_commit": git("rev-parse", "HEAD"), "first_day": first, "last_day": last}]).to_csv(done, index=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
