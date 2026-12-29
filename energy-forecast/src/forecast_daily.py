"""The forecast of every morning: demand and solar output of the next day.

    python src/forecast_daily.py             # download, forecast tomorrow, score the days that are over
    python src/forecast_daily.py --offline   # the same with the files already in data/raw/

It uses what is known at 9:00 (Japan time), even when it runs later, and writes in data/daily/:
- half_hours/YYYY-MM.csv   the forecast and its limits for each half-hour;
- days.csv                 one line per day: peak, risk of a very high peak, temperature, when it was made;
- scores.csv               the errors of each day, once it is over. No TEPCO figure is written.

Lines are only added. A forecast is never changed after it is written, and a day is scored once.

The recipe is the one of the final test, with the correction for Obon and New Year (docs/test_final.md). The models
are those trained at the start of the month: they are trained again at each run, always up to the same day.

`kind` tells when a forecast was made:
- live: before 10:00 the day before, when the market closes;
- late: after 10:00, but before the day starts;
- rebuilt: afterwards, with only what was known at 9:00. Never counted as a real forecast.
"""
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

import intervals
import patient
import peak
import quality
import tepco
import weather
from closures import effect, effect_of
from collect_weather import FOLDER as WEATHER_FOLDER
from collect_weather import collect
from compare_models import PROJECT, WORKERS
from features import area_weather, build_many, half_hours, without_ideas
from known import HALF_HOUR, TEPCO_DELAY, known_at_nine, moment
from models import Linear
from rules import average_of_last_week, last_similar_day
from score_rules import NO_WEATHER
from solar import INPUTS, sun_height
from validate import DAY

RAW, DAILY = PROJECT / "data" / "raw", PROJECT / "data" / "daily"
FIRST_DAY = "2026-06-01"  # first rebuilt day: the intervals and the risk of a peak need 90 known days of errors
MARKET_CLOSES = pd.Timedelta(hours=10)
LIMITS = [f"{side}_{level}" for level in intervals.LEVELS for side in ("low", "high")]
METHOD = "corrected quantiles"
WAIT, TRIES = 180, 6  # seconds between two looks at TEPCO's file, number of looks


def kind_of(day: pd.Timestamp, now: pd.Timestamp) -> str:
    if now < moment(day):
        raise ValueError(f"The forecast of {day:%Y-%m-%d} cannot be made before {moment(day)}.")
    if now < day - DAY + MARKET_CLOSES:
        return "live"
    return "late" if now < day else "rebuilt"


def is_ready(table: pd.DataFrame, day: pd.Timestamp) -> bool:
    """Is everything that should be known at 9:00 really published?"""
    last = moment(day) - TEPCO_DELAY - HALF_HOUR
    needed = table[["demand", "solar"]].reindex(pd.date_range(day - 15 * DAY, last, freq=HALF_HOUR))
    return bool(needed.notna().all().all())


def prepare(table: pd.DataFrame, forecasts: pd.DataFrame, last: pd.Timestamp) -> dict:
    """Inputs up to the day `last`, built from a demand without the effect of the closures, as in src/closures.py."""
    ordinary = table.assign(demand=table["demand"] / effect_of(table.index))
    x = without_ideas(build_many(pd.date_range(weather.FIRST_DAY, last), ordinary, forecasts))
    if x.isna().any().any():
        raise SystemExit(f"Some inputs are empty: {list(x.columns[x.isna().any()])}")
    return {"x": x, "x_solar": x.assign(sun_height=sun_height(x.index))[INPUTS],
            "demand": ordinary["demand"].reindex(x.index), "solar": table["solar"].reindex(x.index)}


def one_forecast(job) -> pd.DataFrame:
    """Forecast and limits learned by LightGBM, for one target and the days of one month."""
    target, x, y, fold = job
    result = intervals.forecast_month((x, y, fold))
    if target == "solar":  # the linear model was kept. The limits are those learned around it
        last_training_day, start, end = fold
        past = x.index < last_training_day + DAY
        result["forecast"] = Linear().fit(x[past], y[past]).predict(x[start:end + DAY - HALF_HOUR])
        result = result.clip(lower=0)
    else:
        result = result.mul(effect_of(result.index), axis=0)
    return result.add_prefix(f"{target}_")


def forecast_days(data: dict, days: pd.DatetimeIndex, workers: int = WORKERS) -> pd.DataFrame:
    """Each month is forecast by models trained on the days known when it starts, as in `validate.folds`."""
    months = pd.Series(days, days).groupby(days.to_period("M")).agg(["min", "max"])
    jobs = [(target, data["x_solar" if target == "solar" else "x"], data[target], (month.start_time - 2 * DAY, first, last))
            for month, first, last in months.itertuples() for target in ("demand", "solar")]
    with ProcessPoolExecutor(workers) as pool:
        parts = list(pool.map(one_forecast, jobs))
    result = pd.concat([pd.concat(parts[number::2]) for number in (0, 1)], axis=1).round()
    return result[result.index.normalize().isin(days)].rename_axis("start")


def add_limits(learned: pd.DataFrame, table: pd.DataFrame, days: pd.DatetimeIndex) -> pd.DataFrame:
    """The published limits of these days: the learned ones, moved according to their misses of the last 90 known days."""
    parts = []
    for target in ("demand", "solar"):
        own = learned.filter(like=f"{target}_").rename(columns=lambda name: name.removeprefix(f"{target}_"))
        limits = intervals.make_intervals(own, table[target].reindex(own.index), days[0], days[-1])
        limits = limits[limits["method"] == METHOD].pivot(index="start", columns="level", values=["low", "high"])
        limits.columns = [f"{target}_published_{side}_{level}" for side, level in limits.columns]
        parts.append(limits.clip(lower=0).round())
    return pd.concat(parts, axis=1)


def describe(day, half: pd.DataFrame, peaks_forecast: pd.Series, peaks: pd.Series, forecasts: pd.DataFrame, now) -> dict:
    hourly = half["demand_forecast"].resample("h").mean()
    chance = peak.probabilities(day, peaks_forecast, peaks)
    temperature = area_weather(known_at_nine(day, NO_HISTORY, forecasts).weather, day)["temperature_2m"]
    return {"day": day, "kind": kind_of(day, now), "made_at": now.isoformat(timespec="seconds"),
            "peak_mw": hourly.max(), "peak_hour": hourly.idxmax().hour, "lowest_mw": hourly.min(),
            "energy_gwh": half["demand_forecast"].sum() / 2000, "very_high_level_mw": chance["level"],
            "very_high_probability": chance["past errors"], "usual_probability": chance["usual frequency"],
            "temperature_min": temperature.min(), "temperature_max": temperature.max(),
            "closure_effect_pct": (effect(day) - 1) * 100,
            "solar_peak_mw": half["solar_forecast"].max(), "solar_gwh": half["solar_forecast"].sum() / 2000}


NO_HISTORY = pd.DataFrame({"demand": [], "solar": []}, pd.DatetimeIndex([]))


def score_day(day: pd.Timestamp, half: pd.DataFrame, table: pd.DataFrame, level: float) -> dict:
    """Errors only. `half`: published forecast of the day."""
    truth, known = table.loc[half.index, ["demand", "solar"]], known_at_nine(day, table, NO_WEATHER)
    error, light = half["demand_forecast"] - truth["demand"], sun_height(half.index) > 0
    peaks = {name: series.resample("h").mean().max() for name, series in (("f", half["demand_forecast"]), ("t", truth["demand"]))}
    result = {"mae_mw": error.abs().mean(), "bias_mw": error.mean(), "mape_pct": (error.abs() / truth["demand"]).mean() * 100,
              "rule_mae_mw": np.abs(last_similar_day(known) - truth["demand"]).mean(),
              "peak_error_mw": peaks["f"] - peaks["t"], "very_high_peak": int(peaks["t"] > level)}
    for target, rows in (("demand", slice(None)), ("solar", light)):
        for limit in intervals.LEVELS:
            low, high = (half[f"{target}_published_{side}_{limit}"][rows] for side in ("low", "high"))
            result[f"{target}_inside_{limit}_pct"] = truth[target][rows].between(low, high).mean() * 100
    result["solar_mae_mw"] = (half["solar_forecast"] - truth["solar"])[light].abs().mean()
    result["solar_rule_mae_mw"] = np.abs(average_of_last_week(known, "solar") - truth["solar"])[light].mean()
    return result


def read_half_hours(folder) -> pd.DataFrame:
    files = sorted((folder / "half_hours").glob("*.csv"))
    return pd.concat([pd.read_csv(path, parse_dates=["start"], index_col="start") for path in files]) if files else pd.DataFrame()


def read_days(path) -> pd.DataFrame:
    return pd.read_csv(path, parse_dates=["day"], index_col="day") if path.exists() else pd.DataFrame()


def add_lines(table: pd.DataFrame, path, digits: int) -> None:
    """Add at the end. What is already written is never touched."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        header = path.read_text(encoding="utf-8").splitlines()[0]
        if header != ",".join([table.index.name, *table.columns]):
            raise SystemExit(f"{path.name}: the columns have changed.")
    with path.open("a", encoding="utf-8", newline="") as file:
        table.round(digits).to_csv(file, header=file.tell() == 0, lineterminator="\n")


def update(table: pd.DataFrame, forecasts: pd.DataFrame, target: pd.Timestamp, now: pd.Timestamp, folder=DAILY) -> list:
    """Forecast every missing day up to `target`, then score what can be scored. Returns the new days."""
    saved = read_half_hours(folder)
    done = saved.index.normalize().unique() if len(saved) else pd.DatetimeIndex([])
    new = pd.date_range(FIRST_DAY, target).difference(done)
    if len(new):
        if len(done) and new[0] < done[-1]:
            raise SystemExit(f"{new[0]:%Y-%m-%d} is missing in the middle of the log.")
        learned = forecast_days(prepare(table, forecasts, target), new)
        everything = pd.concat([saved, learned])[learned.columns]
        # The first 91 days only serve to know past errors: no limits and no line in days.csv for them.
        published = new[new >= pd.Timestamp(FIRST_DAY) + (intervals.MEMORY + 1) * DAY]
        limits = add_limits(everything, table, published)
        half = learned.join(limits)
        peaks, peaks_forecast = peak.daily_peak(table["demand"]), peak.daily_peak(everything["demand_forecast"])
        lines = [describe(day, half.loc[half_hours(day)], peaks_forecast, peaks, forecasts, now) for day in published]
        for month, part in half.groupby(half.index.strftime("%Y-%m")):
            add_lines(part.astype("Int64"), folder / "half_hours" / f"{month}.csv", 0)
        add_lines(pd.DataFrame(lines).set_index("day"), folder / "days.csv", 3)

    days, scored = read_days(folder / "days.csv"), read_days(folder / "scores.csv").index
    half = read_half_hours(folder)
    rows = []
    for day in days.index.difference(scored):
        if day < now.normalize() and table[["demand", "solar"]].reindex(half_hours(day)).notna().all().all():
            rows.append({"day": day, "kind": days.at[day, "kind"], "scored_at": now.isoformat(timespec="seconds"),
                         **score_day(day, half.loc[half_hours(day)], table, days.at[day, "very_high_level_mw"])})
    if rows:
        add_lines(pd.DataFrame(rows).set_index("day"), folder / "scores.csv", 2)
    print(f"{len(new)} days forecast, {len(rows)} days scored")
    return list(new)


def main() -> int:
    offline = "--offline" in sys.argv
    now = pd.Timestamp.now(tz="Asia/Tokyo").tz_localize(None)
    target = now.normalize() + DAY
    if now < moment(target):  # early in the morning: tomorrow is not possible yet
        target -= DAY
    if target in read_days(DAILY / "days.csv").index:
        print(f"The forecast of {target:%Y-%m-%d} is already written.")
        return 0
    if not offline:
        collect(target)
    for number in range(TRIES):
        if not offline:
            tepco.download(RAW / "tepco", f"{now:%Y-%m}", fetch=patient.get, only_last=2 if number else None)
        table = tepco.load(RAW / "tepco")
        if is_ready(table, target):
            break
        if offline or number == TRIES - 1:
            raise SystemExit(f"TEPCO has not published everything needed to forecast {target:%Y-%m-%d}.")
        print("TEPCO's file is not up to date yet: waiting.", flush=True)
        time.sleep(WAIT)
    now = pd.Timestamp.now(tz="Asia/Tokyo").tz_localize(None)
    checks = quality.report(table, now.normalize())
    if ((checks["level"] == "error") & (checks["count"] > 0)).any():
        print(checks[checks["count"] > 0].to_string(index=False))
        raise SystemExit("The TEPCO files have an error: no forecast is made.")
    update(table, weather.load(WEATHER_FOLDER), target, now)
    last = read_days(DAILY / "days.csv").iloc[-1]
    print(last.to_string())
    return 0


if __name__ == "__main__":
    sys.exit(main())
