"""Build the table used by the machine learning models.

Each row answers: "standing at the end of month `origin`, what can we say about
month `date`, which is `horizon` months later (1 to 12)?"

Columns
    country, origin, horizon, date   what is forecast, and from when
    arrivals                         value to forecast (empty for the future)
    target                           log(arrivals) - log(arrivals 12 months before)

  Past arrivals, known at the origin
    log_lag_12, log_lag_24           same month, one and two years before
    log_mean_12                      average level of the last 12 months
    growth_3, growth_12              last 3 / 12 months against one year before

  Calendar, known years in advance
    month, public_holidays, easter_days, school_holiday_days
    ..._change                       difference with the same month one year before

  Exchange rate, known at the origin
    fx_change_12                     change over 12 months (> 0: cheaper Japan)
    fx_level                         last 3 months against the last 3 years
                                     (> 0: Japan is cheaper than usual)

  Weather
    temp_lag_12, rainy_days_lag_12   same month, one year before: known
    actual_..._change                weather of the forecast month: NOT known in
                                     real life, only used to test its value
"""

import numpy as np
import pandas as pd

from config import (
    COUNTRY_CURRENCY,
    COVID_END,
    COVID_START,
    FX_CLEAN_FILE,
    HOLIDAYS_CLEAN_FILE,
    HORIZON,
    WEATHER_CLEAN_FILE,
)

KEYS = ["country", "origin", "horizon", "date"]
PAST_FEATURES = ["log_lag_12", "log_lag_24", "log_mean_12", "growth_3", "growth_12"]
HOLIDAY_COLUMNS = ["public_holidays", "easter_days", "school_holiday_days"]
CALENDAR_FEATURES = ["month", *HOLIDAY_COLUMNS, *(f"{name}_change" for name in HOLIDAY_COLUMNS)]
FX_FEATURES = ["fx_change_12"]
FX_LEVEL_FEATURES = ["fx_level"]
WEATHER_FEATURES = ["temp_lag_12", "rainy_days_lag_12"]
ACTUAL_WEATHER_FEATURES = ["actual_temp_change", "actual_rainy_days_change"]


def hide_covid(arrivals: pd.DataFrame) -> pd.DataFrame:
    """Replace the closed-border months by missing values."""
    hidden = arrivals.astype(float)
    hidden.loc[COVID_START:COVID_END] = np.nan
    return hidden


def build_origin_features(arrivals: pd.Series, rate: pd.Series) -> pd.DataFrame:
    """Features that describe the situation at the end of each month."""
    mean_3 = arrivals.rolling(3).mean()
    mean_12 = arrivals.rolling(12).mean()
    log_rate = np.log(rate.reindex(arrivals.index))
    return pd.DataFrame(
        {
            "log_mean_12": np.log(mean_12),
            "growth_3": np.log(mean_3 / mean_3.shift(12)),
            "growth_12": np.log(mean_12 / mean_12.shift(12)),
            "fx_change_12": log_rate - log_rate.shift(12),
            "fx_level": log_rate.rolling(3).mean() - log_rate.rolling(36).mean(),
        }
    )


def build_date_features(
    arrivals: pd.Series, calendar: pd.DataFrame, weather: pd.DataFrame, dates: pd.DatetimeIndex
) -> pd.DataFrame:
    """Features that describe the month to forecast."""
    log_arrivals = np.log(arrivals.reindex(dates))
    table = pd.DataFrame(index=dates)
    table["arrivals"] = arrivals.reindex(dates)
    table["log_lag_12"] = log_arrivals.shift(12)
    table["log_lag_24"] = log_arrivals.shift(24)
    table["target"] = log_arrivals - table["log_lag_12"]

    table["month"] = dates.month
    calendar = calendar.reindex(dates)
    for name in HOLIDAY_COLUMNS:
        table[name] = calendar[name]
        table[f"{name}_change"] = calendar[name] - calendar[name].shift(12)

    weather = weather.reindex(dates)
    table["temp_lag_12"] = weather["temp_mean"].shift(12)
    table["rainy_days_lag_12"] = weather["rainy_days"].shift(12)
    table["actual_temp_change"] = weather["temp_mean"] - table["temp_lag_12"]
    table["actual_rainy_days_change"] = weather["rainy_days"] - table["rainy_days_lag_12"]
    return table


def build_features(arrivals: pd.DataFrame) -> pd.DataFrame:
    """Return the full table for the countries (columns) of `arrivals`.

    The last origin is the last month of data: its 12 rows are the real forecast.
    """
    rates = pd.read_csv(FX_CLEAN_FILE, parse_dates=["date"], index_col="date")
    weather = pd.read_csv(WEATHER_CLEAN_FILE, parse_dates=["date"], index_col="date")
    holidays = pd.read_csv(HOLIDAYS_CLEAN_FILE, parse_dates=["date"], index_col="date")

    arrivals = hide_covid(arrivals)
    last = arrivals.index.max()
    dates = pd.date_range(arrivals.index.min(), last + pd.DateOffset(months=HORIZON), freq="MS")

    tables = []
    for country in arrivals:
        calendar = holidays[holidays["country"] == country]
        origin_table = build_origin_features(arrivals[country], rates[COUNTRY_CURRENCY[country]])
        date_table = build_date_features(arrivals[country], calendar, weather, dates)
        for horizon in range(1, HORIZON + 1):
            table = origin_table.rename_axis("origin").reset_index()
            table["date"] = table["origin"] + pd.DateOffset(months=horizon)
            table = table.merge(date_table, left_on="date", right_index=True)
            tables.append(table.assign(country=country, horizon=horizon))

    features = pd.concat(tables, ignore_index=True)
    # Without last year or the recent level, there is nothing to start from.
    features = features.dropna(subset=["log_lag_12", "log_mean_12"])
    columns = [
        *KEYS, "arrivals", "target", *PAST_FEATURES, *CALENDAR_FEATURES,
        *FX_FEATURES, *FX_LEVEL_FEATURES, *WEATHER_FEATURES, *ACTUAL_WEATHER_FEATURES,
    ]
    return features[columns].sort_values(KEYS, ignore_index=True)


def find_leaks(arrivals: pd.DataFrame, origin: str) -> list[str]:
    """List the features that change when the months after `origin` change.

    Only the value to forecast may depend on the future.
    """
    origin = pd.Timestamp(origin)
    altered = arrivals.astype(float)
    altered.loc[altered.index > origin] *= 10
    before, after = (
        table[table["origin"] == origin].reset_index(drop=True)
        for table in (build_features(arrivals), build_features(altered))
    )
    if before.empty:
        raise ValueError(f"No row for origin {origin:%Y-%m}")
    known = [name for name in before if name not in ("arrivals", "target")]
    return [name for name in known if not before[name].equals(after[name])]
