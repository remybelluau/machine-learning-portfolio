"""Score of the simple rules: the figure that a model has to beat.

    python src/score_rules.py

Days scored: December 2024 to November 2025, one full year with every season, just before the final test year.
Writes errors only, never TEPCO figures, in data/processed/.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import tepco
from days import is_off
from known import known_at_nine
from rules import RULES

PROJECT = Path(__file__).resolve().parents[1]
FIRST, LAST = "2024-12-01", "2025-11-30"
SEASONS = {12: "winter", 1: "winter", 2: "winter", 3: "spring", 4: "spring", 5: "spring",
           6: "summer", 7: "summer", 8: "summer", 9: "autumn", 10: "autumn", 11: "autumn"}
NO_WEATHER = pd.DataFrame({"time": pd.DatetimeIndex([])}, index=pd.DatetimeIndex([]))  # the rules do not use it


def day_errors(actual: np.ndarray, forecast: np.ndarray) -> dict:
    """Errors of one day of 48 half-hours."""
    gap = np.abs(forecast - actual)
    return {"mae_mw": gap.mean(), "mape_pct": (gap / actual).mean() * 100,
            "peak_error_mw": abs(forecast.max() - actual.max()),
            "peak_time_error_h": abs(int(forecast.argmax()) - int(actual.argmax())) / 2}


def score(table: pd.DataFrame, days) -> pd.DataFrame:
    rows = []
    for day in days:
        actual = table["demand"].loc[day:day + pd.Timedelta(hours=23.5)].to_numpy(float)
        known = known_at_nine(day, table, NO_WEATHER)
        for name, rule in RULES.items():
            rows.append({"day": day, "season": SEASONS[day.month], "kind": "off" if is_off(day) else "working",
                         "rule": name, **day_errors(actual, rule(known))})
    return pd.DataFrame(rows)


def main() -> int:
    table = tepco.load(PROJECT / "data" / "raw" / "tepco")
    table = table[table.index < "2025-12-01"]  # the final test year is dropped before any calculation
    daily = score(table, pd.date_range(FIRST, LAST))
    if daily.isna().any().any():
        raise SystemExit("A rule gave no forecast for some days: the comparison would not be fair.")
    out = PROJECT / "data" / "processed"
    daily.to_csv(out / "rules_daily_errors.csv", index=False, float_format="%.2f")
    measures = ["mae_mw", "mape_pct", "peak_error_mw", "peak_time_error_h"]
    groups = [daily.assign(group=daily[column] if column else "all days") for column in (None, "season", "kind")]
    summary = pd.concat(groups).groupby(["group", "rule"], sort=False)[measures].mean()
    summary.insert(0, "days", pd.concat(groups).groupby(["group", "rule"], sort=False).size())
    summary.round(2).to_csv(out / "rules_score.csv")
    print(summary.round(2).to_string())
    return 0


if __name__ == "__main__":
    sys.exit(main())
