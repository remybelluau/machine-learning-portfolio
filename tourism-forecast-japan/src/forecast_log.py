"""Keep every published forecast, to compare it later with reality.

data/processed/forecast_log.csv:
    published_on   day the forecast was made
    origin         last month of arrivals known that day
    series, date   group or country, month forecast
    forecast, low, high, naive   as published (naive = same month last year)

Rows are only added, never changed: once JNTO publishes a month, the error of the
forecast is a fair check, because nobody knew the figure when it was made.
"""

import pandas as pd

from config import FORECAST_LOG_FILE

COLUMNS = ["published_on", "origin", "series", "date", "forecast", "low", "high", "naive"]


def load_log() -> pd.DataFrame:
    """Every forecast published so far (empty table if there is none)."""
    if not FORECAST_LOG_FILE.exists():
        return pd.DataFrame(columns=COLUMNS)
    return pd.read_csv(FORECAST_LOG_FILE, parse_dates=["published_on", "origin", "date"])


def add_to_log(forecast: pd.DataFrame, published_on: pd.Timestamp | None = None) -> bool:
    """Add a forecast to the log, unless one was already published from the same month."""
    log = load_log()
    origin = forecast["origin"].max()
    if len(log) and origin <= log["origin"].max():
        print(f"Log unchanged: a forecast from {origin:%Y-%m} or later is already published")
        return False
    day = (published_on or pd.Timestamp.today()).normalize()
    new = forecast.assign(published_on=day)[COLUMNS]
    log = pd.concat([log, new], ignore_index=True) if len(log) else new
    log.to_csv(FORECAST_LOG_FILE, index=False, date_format="%Y-%m-%d")
    print(f"{len(new)} rows added -> {FORECAST_LOG_FILE}")
    return True


def check_log(log: pd.DataFrame, actual: pd.DataFrame) -> pd.DataFrame:
    """Forecasts of the months published since, with their error in %.

    `actual` has one row per month and one column per series.
    """
    real = actual.rename_axis("date").melt(ignore_index=False, var_name="series", value_name="actual").dropna()
    table = log.merge(real.reset_index(), on=["series", "date"])
    table["months_ahead"] = (table["date"].dt.year - table["origin"].dt.year) * 12 + (
        table["date"].dt.month - table["origin"].dt.month
    )
    for column in ("forecast", "naive"):
        table[f"{column}_error"] = 100 * (table[column] / table["actual"] - 1)
    table["inside"] = table["actual"].between(table["low"], table["high"])
    return table.sort_values(["series", "date", "origin"], ignore_index=True)
