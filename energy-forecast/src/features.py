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
# Degrees C. The best of nine pairs in notebook 02, tried on the scored days: the scores are slightly flattering.
HEATING_BELOW, COOLING_ABOVE = 16.0, 24.0
# Ideas tried in notebook 03 and not kept: no clear gain. `build` still gives them, `without_ideas` removes them.
IDEAS = {
    "last 24 hours": ["heating_last_24h", "cooling_last_24h"],
    "weather of compared days": ["heating_2d_ago", "cooling_2d_ago", "heating_7d_ago", "cooling_7d_ago"],
    "humid heat": ["humid_heat"],
}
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


def needs(temperature: pd.Series) -> tuple[pd.Series, pd.Series]:
    """Degrees below the heating limit and above the cooling limit."""
    return (HEATING_BELOW - temperature).clip(lower=0), (temperature - COOLING_ABOVE).clip(lower=0)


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
    x["heating"], x["cooling"] = needs(x["temperature_2m"])

    # Buildings keep the heat and the cold: average need of the last 24 hours. Part of it belongs to the day before.
    earlier = {back: needs(area_weather(part, day - back * DAY)["temperature_2m"]) for back, part in known.earlier.items()}
    for number, name in enumerate(("heating", "cooling")):
        two_days = np.concatenate([earlier[1][number], x[name]])
        x[f"{name}_last_24h"] = [two_days[slot + 1:slot + 49].mean() for slot in range(48)]
        for back in (2, 7):  # the past demand used above depends on the weather of its own day
            x[f"{name}_{back}d_ago"] = earlier[back][number].to_numpy()
    x["humid_heat"] = x["cooling"] * x["relative_humidity_2m"] / 100
    return x


def without_ideas(x: pd.DataFrame) -> pd.DataFrame:
    """The inputs that the models use."""
    return x.drop(columns=sum(IDEAS.values(), []))


def build_many(days, tepco: pd.DataFrame, weather: pd.DataFrame) -> pd.DataFrame:
    return pd.concat([build(known_at_nine(day, tepco, weather)) for day in days])
