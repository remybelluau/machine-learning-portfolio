"""Download daily Tokyo weather from Open-Meteo and summarise it by month.

Usage: python src/collect_weather.py

Output columns:
    date        first day of the month
    temp_mean   average temperature (°C)
    rainy_days  number of days with at least 1 mm of precipitation
"""

import pandas as pd
import requests

from config import (
    RAINY_DAY_MM,
    START_DATE,
    WEATHER_CLEAN_FILE,
    WEATHER_LATITUDE,
    WEATHER_LONGITUDE,
    WEATHER_MODEL,
    WEATHER_RAW_FILE,
    WEATHER_URL,
)


def download_daily_weather() -> pd.DataFrame:
    """Return one row per day, up to the last day of the previous month."""
    end_date = pd.Timestamp.today().normalize().replace(day=1) - pd.Timedelta(days=1)
    params = {
        "latitude": WEATHER_LATITUDE,
        "longitude": WEATHER_LONGITUDE,
        "start_date": START_DATE,
        "end_date": f"{end_date:%Y-%m-%d}",
        "daily": "temperature_2m_mean,precipitation_sum",
        "models": WEATHER_MODEL,
        "timezone": "Asia/Tokyo",
    }
    response = requests.get(WEATHER_URL, params=params, timeout=120)
    response.raise_for_status()
    daily = pd.DataFrame(response.json()["daily"])
    daily["time"] = pd.to_datetime(daily["time"])
    WEATHER_RAW_FILE.parent.mkdir(parents=True, exist_ok=True)
    daily.to_csv(WEATHER_RAW_FILE, index=False)
    return daily


def summarise_by_month(daily: pd.DataFrame) -> pd.DataFrame:
    """Turn daily values into monthly ones, keeping complete months only."""
    # ERA5 is published a few days late: the latest days can be empty.
    daily = daily.dropna()
    daily = daily.assign(
        date=daily["time"].dt.to_period("M").dt.to_timestamp(),
        is_rainy=daily["precipitation_sum"] >= RAINY_DAY_MM,
    )
    monthly = daily.groupby("date").agg(
        temp_mean=("temperature_2m_mean", "mean"),
        rainy_days=("is_rainy", "sum"),
        days=("time", "size"),
    )
    is_complete = monthly["days"] == monthly.index.days_in_month
    if not is_complete.iloc[:-1].all():
        raise ValueError(f"Incomplete months: {list(monthly.index[~is_complete])}")
    return monthly[is_complete].drop(columns="days").round({"temp_mean": 2}).reset_index()


def collect_weather() -> pd.DataFrame:
    """Download, summarise and save the monthly weather."""
    monthly = summarise_by_month(download_daily_weather())
    WEATHER_CLEAN_FILE.parent.mkdir(parents=True, exist_ok=True)
    monthly.to_csv(WEATHER_CLEAN_FILE, index=False)
    print(f"{len(monthly)} months to {monthly['date'].max():%Y-%m} -> {WEATHER_CLEAN_FILE}")
    return monthly


if __name__ == "__main__":
    collect_weather()
