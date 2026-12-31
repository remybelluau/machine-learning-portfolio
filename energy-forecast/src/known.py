"""What is known when the forecast is made: 9:00 (Japan time) the day before.

Every input of every model and rule goes through `known_at_nine`. Nothing else may read the tables.
"""
from dataclasses import dataclass

import pandas as pd

from weather import run_for

HALF_HOUR = pd.Timedelta(minutes=30)
TEPCO_DELAY = pd.Timedelta(hours=1)    # TEPCO plans to publish each half-hour within one hour
WEATHER_DELAY = pd.Timedelta(hours=6)  # Open-Meteo: a global run is available 4 to 6 hours after its start
EARLIER_DAYS = (1, 2, 7)
JAPAN = pd.Timedelta(hours=9)          # ahead of UTC


@dataclass(frozen=True)
class Known:
    day: pd.Timestamp       # the day to forecast
    history: pd.DataFrame   # TEPCO half-hours already published
    weather: pd.DataFrame   # hourly forecast of the day, from a run already published
    earlier: dict           # the same for the days before: {2: forecast that was made for two days before}


def moment(day: pd.Timestamp) -> pd.Timestamp:
    """When the forecast of this day is made."""
    return day.normalize() - pd.Timedelta(days=1) + pd.Timedelta(hours=9)


def one_run(day: pd.Timestamp, weather: pd.DataFrame) -> pd.DataFrame:
    """The forecast of this day, always from the same run, never a later one that might be ready just in time."""
    first, last = weather.index.searchsorted(run_for(day)), weather.index.searchsorted(run_for(day), side="right")
    part = weather.iloc[first:last]
    return part[(part["time"].dt.normalize() == day.normalize()).to_numpy()]


def known_at_nine(day: pd.Timestamp, tepco: pd.DataFrame, weather: pd.DataFrame) -> Known:
    """`tepco`: index = start of the half-hour, sorted. `weather`: index = run_utc, sorted, columns time, point, variables."""
    now = moment(day)
    history = tepco.loc[:now - TEPCO_DELAY - HALF_HOUR]
    run = run_for(day)
    if run + JAPAN + WEATHER_DELAY >= now:
        raise ValueError(f"The weather run of {run} UTC is not published before {now}")
    earlier = {back: one_run(day - pd.Timedelta(days=back), weather) for back in EARLIER_DAYS}  # older runs
    return Known(day.normalize(), history, one_run(day, weather), earlier)
