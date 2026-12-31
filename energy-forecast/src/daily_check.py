"""Is the daily recipe, forecast corrected for Obon and New Year with its own limits, as good as the final test says?

    python src/daily_check.py      # after src/final_test.py, about 10 minutes

The final test scored the correction, and the limits and the risk of a peak around the main model. The daily forecast puts
them together. This checks, on the same year, that nothing breaks. It is a check of the program, not a new score: the year
has already been used, and nothing was chosen here.
"""
import sys

import pandas as pd

import peak
import tepco
import tepco_hourly
import weather
from compare_models import OUT
from features import half_hours
from forecast_daily import RAW, add_limits, forecast_days, prepare, score_day

FIRST, LAST = "2025-12-01", "2026-11-30"
WARM_UP = "2025-09-01"


def main() -> int:
    table = tepco.load(RAW / "tepco").loc[:LAST]
    data = prepare(table, weather.load(RAW / "weather"), pd.Timestamp(LAST))
    learned = forecast_days(data, pd.date_range(WARM_UP, LAST))
    learned.to_pickle(RAW / "daily_check.pkl")
    days = pd.date_range(FIRST, LAST)
    half = learned.join(add_limits(learned, table, days))
    peaks = pd.concat([peak.daily_peak(tepco_hourly.load()), peak.daily_peak(table["demand"])])
    forecast = peak.daily_peak(learned["demand_forecast"])
    chance = pd.DataFrame([peak.probabilities(day, forecast, peaks) for day in days], index=days)
    scores = pd.DataFrame([score_day(day, half.loc[half_hours(day)], table, chance.at[day, "level"]) for day in days], index=days)
    event, alert = scores["very_high_peak"], chance["past errors"] >= 0.3
    result = scores.drop(columns=["very_high_peak", "bias_mw", "peak_error_mw"]).mean()
    result["brier"] = ((chance["past errors"] - event) ** 2).mean()
    result["brier_usual_frequency"] = ((chance["usual frequency"] - event) ** 2).mean()
    result["very_high_peaks"], result["announced"], result["false_alerts"] = event.sum(), event[alert].sum(), (event[alert] == 0).sum()
    result.rename_axis("measure").rename("value").round(3).to_csv(OUT / "daily_check.csv")
    print(result.round(3).to_string())
    return 0


if __name__ == "__main__":
    sys.exit(main())
