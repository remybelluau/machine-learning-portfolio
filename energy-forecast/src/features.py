"""The inputs of the models: 48 rows per day, built only from what is known at 9:00 the day before."""
import numpy as np
import pandas as pd

from days import is_off
from known import Known, known_at_nine
from weather import VARIABLES

# People living in each prefecture, 2020 census (Statistics Bureau of Japan). They weight the eight places.
# Assumption: electricity follows population. Factories and eastern Shizuoka are not represented.
PEOPLE = {"Tokyo": 14_047_594, "Yokohama": 9_237_337, "Saitama": 7_344_765, "Chiba": 6_284_480,
          "Mito": 2_867_009, "Utsunomiya": 1_933_146, "Maebashi": 1_939_110, "Kofu": 809_974}
HEATING_BELOW, COOLING_ABOVE = 18.0, 22.0  # degrees C, chosen by hand, tested in notebook 02
DAY = pd.Timedelta(days=1)


def half_hours(day: pd.Timestamp) -> pd.DatetimeIndex:
    return pd.date_range(day, periods=48, freq="30min", name="start")


def same_slots(series: pd.Series, day: pd.Timestamp, back: int) -> np.ndarray:
    """The 48 values of `back` days before. Empty where nothing is known."""
    return series.reindex(half_hours(day - back * DAY)).to_numpy(float)


def area_weather(forecast: pd.DataFrame, day: pd.Timestamp) -> pd.DataFrame:
    """Average of the places, weighted by population, for each half-hour."""
    slots = half_hours(day)
    if forecast.empty:
        return pd.DataFrame(np.nan, slots, VARIABLES)
    weights = forecast["point"].map(PEOPLE)
    hourly = forecast[VARIABLES].mul(weights, axis=0).groupby(forecast["time"]).sum(min_count=len(PEOPLE))
    hourly /= sum(PEOPLE.values())
    # Radiation is the average of the hour BEFORE its time stamp: 13:00 describes 12:00 to 13:00.
    # The value of 23:00 to 24:00 is stamped the day after: it is night, so 0.
    radiation = hourly.pop("shortwave_radiation").shift(-1, fill_value=0.0)
    table = hourly.reindex(slots).interpolate(limit=1)
    table["shortwave_radiation"] = radiation.reindex(slots).ffill(limit=1)
    return table[VARIABLES]


def build(known: Known) -> pd.DataFrame:
    day, history = known.day, known.history
    slots = half_hours(day)
    x = pd.DataFrame(index=slots)

    # Calendar
    x["slot"] = np.arange(48)
    x["weekday"] = day.day_of_week
    x["off"] = float(is_off(day))
    for shift in (-7, -2, -1, 1):
        x[f"off_{'plus' if shift > 0 else 'minus'}_{abs(shift)}d"] = float(is_off(day + shift * DAY))
    angle = 2 * np.pi * day.day_of_year / 365.25
    x["season_sin"], x["season_cos"] = np.sin(angle), np.cos(angle)

    # Recent past. The day before is not finished at 9:00: only its first hours are known.
    this_morning = pd.date_range(day - DAY, periods=16, freq="30min")  # 0:00 to 7:30
    for target in ("demand", "solar"):
        series = history[target]
        for back in (2, 7, 14):
            x[f"{target}_{back}d_ago"] = same_slots(series, day, back)
        week = series.reindex(pd.date_range(day - 8 * DAY, day - DAY, freq="30min", inclusive="left"))
        x[f"{target}_week_mean"] = week.mean() if week.notna().mean() > 0.9 else np.nan
    x["demand_this_morning"] = history["demand"].reindex(this_morning).mean()
    x["demand_same_morning_last_week"] = history["demand"].reindex(this_morning - 7 * DAY).mean()

    # Weather forecast
    table = area_weather(known.weather, day)
    x[VARIABLES] = table[VARIABLES]
    x["heating"] = (HEATING_BELOW - x["temperature_2m"]).clip(lower=0)
    x["cooling"] = (x["temperature_2m"] - COOLING_ABOVE).clip(lower=0)
    return x


def build_many(days, tepco: pd.DataFrame, weather: pd.DataFrame) -> pd.DataFrame:
    return pd.concat([build(known_at_nine(day, tepco, weather)) for day in days])
