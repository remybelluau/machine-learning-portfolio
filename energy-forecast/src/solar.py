"""Solar output of the area, for the 48 half-hours of the next day.

    python src/solar.py             # train and score
    python src/solar.py --reuse     # score again the forecasts already in data/raw/

Only half-hours of daylight are scored: a forecast of zero at night has no merit. No percentage of the output: it would
explode at sunrise. The error is given in MW and in % of the highest output seen before the scored year.

Rule written before seeing any result: a model must be clearly better than the best simple rule (95% interval above
zero). Between two models that are not clearly different, the simplest is kept, in this order: linear, LightGBM, both.
"""
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

import intervals
import tepco
from compare_models import LAST_DEVELOPMENT_DAY, OUT, PROJECT, WORKERS, compare, interval, read_inputs
from known import known_at_nine
from models import Linear, Trees
from rules import SOLAR_RULES
from score_rules import FIRST, LAST, NO_WEATHER, SEASONS
from validate import DAY, folds

INPUTS = ["slot", "season_sin", "season_cos", "solar_2d_ago", "solar_7d_ago", "solar_14d_ago", "solar_week_mean",
          "temperature_2m", "relative_humidity_2m", "cloud_cover", "shortwave_radiation", "sun_height"]
MODELS = ["linear", "lightgbm", "linear_then_lightgbm"]
KEPT = "linear"  # clearly better than the two others, and the simplest: see notebook 06
LATITUDE, LONGITUDE = 35.69, 139.69  # Tokyo


def sun_height(starts: pd.DatetimeIndex) -> np.ndarray:
    """Height of the sun above the horizon in degrees, in the middle of each half-hour. Usual formulas, within about 1 degree."""
    middle = starts + pd.Timedelta(minutes=15)
    day = middle.day_of_year.to_numpy()
    declination = np.radians(23.45) * np.sin(2 * np.pi * (284 + day) / 365)
    b = 2 * np.pi * (day - 81) / 364
    equation_of_time = 9.87 * np.sin(2 * b) - 7.53 * np.cos(b) - 1.5 * np.sin(b)  # minutes
    clock = middle.hour.to_numpy() + middle.minute.to_numpy() / 60
    solar_time = clock + (4 * (LONGITUDE - 135) + equation_of_time) / 60  # Japan time follows longitude 135
    angle, latitude = np.radians(15 * (solar_time - 12)), np.radians(LATITUDE)
    return np.degrees(np.arcsin(np.sin(latitude) * np.sin(declination)
                                + np.cos(latitude) * np.cos(declination) * np.cos(angle)))


def forecast_month(job) -> pd.DataFrame:
    """Every model, plus the limits of `intervals.forecast_month`, never below zero."""
    x, y, (last_training_day, start, end) = job
    past, month = x.index < last_training_day + DAY, (x.index >= start) & (x.index < end + DAY)
    result = intervals.forecast_month(job).rename(columns={"forecast": "linear_then_lightgbm"})
    result["linear"] = Linear().fit(x[past], y[past]).predict(x[month])
    result["lightgbm"] = Trees().fit(x[past], y[past]).predict(x[month])
    return result.clip(lower=0)


def rule_forecasts(solar: pd.DataFrame, days) -> pd.DataFrame:
    parts = []
    for day in days:
        known = known_at_nine(day, solar, NO_WEATHER)
        parts.append(pd.DataFrame({name: rule(known, "solar") for name, rule in SOLAR_RULES.items()},
                                  pd.date_range(day, periods=48, freq="30min")))
    return pd.concat(parts)


def main() -> int:
    x, _ = read_inputs()
    x = x.assign(sun_height=sun_height(x.index))[INPUTS]
    table = tepco.load(PROJECT / "data" / "raw" / "tepco").loc[:LAST_DEVELOPMENT_DAY]
    y = table["solar"].reindex(x.index)
    saved = OUT.parent / "raw" / "solar_forecasts.pkl"
    if "--reuse" in sys.argv:
        models = pd.read_pickle(saved)
    else:
        with ProcessPoolExecutor(WORKERS) as pool:
            models = pd.concat(pool.map(forecast_month, [(x, y, fold) for fold in folds(intervals.WARM_UP, LAST)]))
        models.to_pickle(saved)

    forecasts = models.loc[FIRST:, MODELS].join(rule_forecasts(table, pd.date_range(FIRST, LAST)))
    daylight = sun_height(forecasts.index) > 0
    truth, days = y[forecasts.index], forecasts.index.normalize()
    highest = y[:pd.Timestamp(FIRST) - DAY].max()
    print(f"{daylight.sum():,} half-hours of daylight. At night, highest output: {truth[~daylight].max():.0f} MW")
    if forecasts.isna().any().any():
        raise SystemExit("Some forecasts are empty.")
    errors = forecasts.sub(truth, axis=0)[daylight]
    daily = errors.abs().groupby(days[daylight]).mean().rename_axis("day")
    daily.round(2).to_csv(OUT / "solar_daily_errors.csv")
    score = pd.DataFrame({"mae_mw": daily.mean(), "pct_of_highest": daily.mean() / highest * 100, "bias_mw": errors.mean()})
    score = score.join(daily.groupby(daily.index.month.map(SEASONS), sort=False).mean().T)
    score.round(2).rename_axis("forecast").to_csv(OUT / "solar_score.csv")
    best_rule = daily[list(SOLAR_RULES)].mean().idxmin()
    pairs = [(name, best_rule) for name in MODELS]
    pairs += [("lightgbm", "linear"), ("linear_then_lightgbm", "linear"), ("linear_then_lightgbm", "lightgbm")]
    gains = compare(daily.reset_index().melt("day", var_name="rule", value_name="mae_mw"), pairs)
    gains.round(1).to_csv(OUT / "solar_gain.csv", index=False)
    print(score.round(2).to_string(), "\n", gains.round(1).to_string())

    # Intervals around the model kept: same methods and same rule as for the demand. The learned limits start from the
    # linear model too.
    renamed = models.rename(columns={KEPT: "forecast"})
    limits = intervals.make_intervals(renamed, y[models.index], FIRST, LAST)
    limits[["low", "high"]] = limits[["low", "high"]].clip(lower=0)
    limits.to_pickle(OUT.parent / "raw" / "solar_intervals.pkl")
    scored = intervals.score(limits, y)
    scored = scored[sun_height(pd.DatetimeIndex(scored["start"])) > 0]
    summary = intervals.summarise(scored).drop(columns="whole_days_inside_pct")
    summary = summary[summary["kind"].isin(["all", "season"])]
    summary.round(1).to_csv(OUT / "solar_intervals_score.csv", index=False)
    print(summary.round(1).to_string())
    per_day = scored.groupby(["level", "method", scored["start"].dt.normalize()])["score"].mean().unstack("method")
    for level in intervals.LEVELS:
        gain = (per_day.loc[level, "past errors"] - per_day.loc[level, "corrected quantiles"]).to_numpy()
        print(f"Interval score at {level}%, corrected quantiles against past errors: {gain.mean():.0f} MW better", np.round(interval(gain)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
