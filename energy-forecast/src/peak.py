"""How likely is a very high peak tomorrow?

    python src/peak.py      # after src/intervals.py and src/tepco_hourly.py

Peak of a day: its highest hourly demand (average of two half-hours, to compare with the older hourly files).
"Very high": above the level that only 10% of the days exceeded in the same season of the two years before.
This level is therefore known before the season starts.

Two ways to turn the forecast of the peak into a probability, both from the last 90 known days of errors:
- past errors: how many of these errors, added to today's forecast, would go above the level?
- normal curve: the same with a bell curve of the same average and spread.
They are compared with the usual frequency: how often the same month exceeded the level in the two years before.

Rule written before seeing any result: a method is useful only if its Brier score is clearly better than the usual
frequency (95% interval above zero). If the two methods are close, the simplest, past errors, is kept.
"""
import sys
from statistics import NormalDist

import numpy as np
import pandas as pd

import tepco
import tepco_hourly
from compare_models import LAST_DEVELOPMENT_DAY, OUT, PROJECT, interval
from intervals import MEMORY
from score_rules import FIRST, LAST, SEASONS
from validate import DAY

SHARE = 0.10
METHODS = ["past errors", "normal curve"]


def daily_peak(series: pd.Series) -> pd.Series:
    hourly = series.resample("h").mean()
    return hourly.groupby(hourly.index.normalize()).max()


def season_of(days: pd.DatetimeIndex) -> pd.MultiIndex:
    """(year, season). December belongs to the winter of the next year."""
    return pd.MultiIndex.from_arrays([days.year + (days.month == 12), days.month.map(SEASONS)])


def reference_days(peaks: pd.Series, day: pd.Timestamp) -> pd.Series:
    """Peaks of the same season, one and two years before."""
    year, season = season_of(pd.DatetimeIndex([day]))[0]
    keys = season_of(peaks.index)
    return peaks[(keys.get_level_values(1) == season) & keys.get_level_values(0).isin([year - 2, year - 1])]


def probabilities(day: pd.Timestamp, forecast: pd.Series, peaks: pd.Series) -> dict:
    """What can be said at 9:00 the day before. The last complete day is two days before `day`."""
    before = reference_days(peaks, day)
    level = before.quantile(1 - SHARE)
    known = slice(day - (MEMORY + 1) * DAY, day - 2 * DAY)
    errors = peaks.loc[known] - forecast.loc[known]
    if len(errors) < MEMORY or errors.isna().any():
        raise ValueError(f"Fewer than {MEMORY} days of errors are known for {day:%Y-%m-%d}.")
    above = (forecast[day] + errors > level).sum()
    curve = NormalDist(forecast[day] + errors.mean(), errors.std())
    same_month = before[before.index.month == day.month]
    return {"level": level, "past errors": (above + 0.5) / (len(errors) + 1),  # never exactly 0 or 1
            "normal curve": 1 - curve.cdf(level), "usual frequency": (same_month > level).mean()}


def calibration(table: pd.DataFrame, method: str) -> pd.DataFrame:
    """When the forecast says 30%, does it happen 30% of the time?"""
    groups = pd.cut(table[method] * 100, [0, 5, 20, 50, 80, 100], include_lowest=True,
                    labels=["0 to 5%", "5 to 20%", "20 to 50%", "50 to 80%", "80 to 100%"])
    result = table.groupby(groups, observed=False).agg(days=("event", "size"), announced_pct=(method, "mean"),
                                                       happened_pct=("event", "mean"), events=("event", "sum"))
    result[["announced_pct", "happened_pct"]] *= 100
    return result.rename_axis("announced").reset_index()


def main() -> int:
    recent = tepco.load(PROJECT / "data" / "raw" / "tepco").loc[:LAST_DEVELOPMENT_DAY, "demand"]
    peaks = pd.concat([daily_peak(tepco_hourly.load()), daily_peak(recent)])
    forecast = daily_peak(pd.read_pickle(PROJECT / "data" / "raw" / "current_forecasts.pkl")["forecast"])
    days = pd.date_range(FIRST, LAST)
    table = pd.DataFrame([probabilities(day, forecast, peaks) for day in days], index=days.rename("day"))
    table["event"] = (peaks.reindex(days) > table["level"]).to_numpy(float)
    table["season"] = days.month.map(SEASONS)
    table.drop(columns="level").round(4).to_csv(OUT / "peak_daily.csv")

    rows = []
    usual = (table["usual frequency"] - table["event"]) ** 2
    for name, part in [("all days", table), *table.groupby("season", sort=False)]:
        for method in ["usual frequency", *METHODS]:
            brier = (part[method] - part["event"]) ** 2
            gain = (usual[part.index] - brier).to_numpy()
            low, high = interval(gain) if name == "all days" and method in METHODS else (np.nan, np.nan)
            rows.append({"group": name, "days": len(part), "events": int(part["event"].sum()), "method": method,
                         "announced_events": part[method].sum(), "brier": brier.mean(), "gain": gain.mean(),
                         "low_95": low, "high_95": high})
    score = pd.DataFrame(rows)
    score.round(4).to_csv(OUT / "peak_score.csv", index=False)
    difference = ((table["normal curve"] - table["event"]) ** 2 - (table["past errors"] - table["event"]) ** 2).to_numpy()
    print(score.round(4).to_string(), "\nPast errors against normal curve:", difference.mean().round(5), np.round(interval(difference), 5))
    calibrations = pd.concat([calibration(table, method).assign(method=method) for method in METHODS])
    calibrations.round(1).to_csv(OUT / "peak_calibration.csv", index=False)
    print(calibrations.round(1).to_string())

    alerts = []
    for limit in (0.1, 0.2, 0.3, 0.5):
        alert = table["past errors"] >= limit
        alerts.append({"alert_from_pct": limit * 100, "alerts": int(alert.sum()), "events_caught": int(table["event"][alert].sum()),
                       "events_missed": int(table["event"][~alert].sum()), "false_alerts": int((table["event"][alert] == 0).sum())})
    alerts = pd.DataFrame(alerts)
    alerts.to_csv(OUT / "peak_alerts.csv", index=False)
    print(alerts.to_string())
    return 0


if __name__ == "__main__":
    sys.exit(main())
