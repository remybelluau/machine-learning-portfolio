"""Where do the remaining errors of the demand model come from? Development year only.

    python src/error_analysis.py      # after src/intervals.py and src/weather_quality.py

Each day's error has two parts: the level (the whole day is too high or too low) and the shape (what is left once the level
is corrected). Error = forecast - reality: above zero, too much demand was forecast.
"""
import sys

import numpy as np
import pandas as pd

import tepco
from closures import effect
from compare_models import LAST_DEVELOPMENT_DAY, OUT, PROJECT
from days import is_off
from score_rules import FIRST, LAST

LARGE = 0.10  # share of the days called "worst days"


def split(error: pd.Series) -> pd.DataFrame:
    """One line per day, in MW: average size of the error, level, size of what is left."""
    day = error.index.normalize()
    level = error.groupby(day).transform("mean")
    return pd.DataFrame({"mae_mw": error.abs().groupby(day).mean(), "level_mw": level.groupby(day).first(),
                         "shape_mw": (error - level).abs().groupby(day).mean()}).rename_axis("day")


def main() -> int:
    truth = tepco.load(PROJECT / "data" / "raw" / "tepco").loc[FIRST:LAST_DEVELOPMENT_DAY, "demand"]
    forecast = pd.read_pickle(PROJECT / "data" / "raw" / "current_forecasts.pkl")["forecast"].loc[FIRST:LAST]
    error = forecast - truth
    daily = split(error)
    daily["kind"] = ["around the breaks" if effect(day) != 1 else "other day off" if is_off(day) else "other working day"
                     for day in daily.index]
    daily["month"] = daily.index.strftime("%Y-%m")
    weather = pd.read_csv(OUT / "weather_daily.csv", parse_dates=["day"], index_col="day")
    daily["mae_known_weather_mw"] = weather["demand_error_observed_weather"]
    daily.round(1).to_csv(OUT / "error_analysis_daily.csv")

    total = daily["mae_mw"].sum()
    rows = []
    for column in ("kind", "month"):
        for name, part in daily.groupby(column):
            rows.append({"by": column, "group": name, "days": len(part), "mae_mw": part["mae_mw"].mean(), "level_mw": part["level_mw"].mean(),
                         "shape_mw": part["shape_mw"].mean(), "share_of_days_pct": len(part) / len(daily) * 100,
                         "share_of_error_pct": part["mae_mw"].sum() / total * 100})
    groups = pd.DataFrame(rows).round(1)
    groups.to_csv(OUT / "error_analysis_groups.csv", index=False)

    hours = pd.DataFrame({"mae_mw": error.abs().groupby(error.index.hour).mean(), "level_mw": error.groupby(error.index.hour).mean()})
    hours.rename_axis("hour").round(1).to_csv(OUT / "error_analysis_hours.csv")

    worst = daily.nlargest(int(np.ceil(LARGE * len(daily))), "mae_mw")
    facts = {"average size of the level (MW)": daily["level_mw"].abs().mean(), "average size of the shape (MW)": daily["shape_mw"].mean(),
             "share of the error on the worst 10% of days (%)": worst["mae_mw"].sum() / total * 100,
             "worst days around the breaks": (worst["kind"] == "around the breaks").sum(), "worst days": len(worst),
             "worst days with much less error if the weather were known": (worst["mae_known_weather_mw"] < worst["mae_mw"] / 2).sum(),
             "link between the level of a day and of the day before": daily["level_mw"].autocorr(1),
             "link with two days before, the last known at 9:00": daily["level_mw"].autocorr(2)}
    pd.Series(facts, name="value").rename_axis("fact").round(2).to_csv(OUT / "error_analysis_facts.csv")
    print(groups.to_string(), "\n\n", pd.Series(facts).round(2).to_string(), "\n\n", daily.nlargest(10, "mae_mw").round(0).to_string())
    return 0


if __name__ == "__main__":
    sys.exit(main())
