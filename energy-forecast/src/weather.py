"""Archived weather forecasts: one ECMWF run per day, as it was known the day before.

A forecast for day D is made at 9:00 on D-1 (Japan time). The run used starts at 12:00 UTC on D-2,
which is 21:00 in Japan. It is published 4 to 6 hours later, long before 9:00.
Source: https://open-meteo.com/en/docs/single-runs-api (CC BY 4.0)
"""
import io
import json
import urllib.parse

import pandas as pd

from tepco import get

URL = "https://single-runs-api.open-meteo.com/v1/forecast?"
VARIABLES = ["temperature_2m", "relative_humidity_2m", "shortwave_radiation", "cloud_cover"]
FIRST_DAY = "2024-03-16"  # the archive starts with the runs of 14 March 2024
# Capitals of the eight prefectures that TEPCO supplies entirely. Weights: see src/features.py.
POINTS = {
    "Tokyo": (35.69, 139.69), "Yokohama": (35.45, 139.64), "Saitama": (35.86, 139.65), "Chiba": (35.61, 140.12),
    "Mito": (36.34, 140.45), "Utsunomiya": (36.57, 139.88), "Maebashi": (36.39, 139.06), "Kofu": (35.66, 138.57),
}


def run_for(day: pd.Timestamp) -> pd.Timestamp:
    """Start (UTC) of the run used to forecast this day."""
    return day.normalize() - pd.Timedelta(days=2) + pd.Timedelta(hours=12)


def forecast_for(day: pd.Timestamp, fetch=get) -> pd.DataFrame:
    """Hourly forecast of the 24 hours of this day, for every point."""
    query = urllib.parse.urlencode({
        "latitude": ",".join(str(lat) for lat, _ in POINTS.values()),
        "longitude": ",".join(str(lon) for _, lon in POINTS.values()),
        "hourly": ",".join(VARIABLES), "models": "ecmwf_ifs", "timezone": "Asia/Tokyo",
        "forecast_days": 4, "run": f"{run_for(day):%Y-%m-%dT%H:%M}",
    })
    answer = json.loads(fetch(URL + query))
    tables = []
    for point, place in zip(POINTS, answer, strict=True):
        table = pd.DataFrame(place["hourly"])
        table["time"] = pd.to_datetime(table["time"])
        table = table[table["time"].dt.normalize() == day.normalize()]
        tables.append(table.assign(point=point))
    return pd.concat(tables, ignore_index=True)


def load(folder) -> pd.DataFrame:
    """All the forecasts saved by src/collect_weather.py. The index is the start of the run (UTC)."""
    files = sorted(folder.glob("*.csv"))
    if not files:
        raise FileNotFoundError(f"No weather file in {folder}. Run src/collect_weather.py first.")
    header = files[0].read_text(encoding="utf-8").splitlines()[0]
    lines = [header]
    for path in files:  # read as one file: much faster than one table per day
        first, *rest = path.read_text(encoding="utf-8").splitlines()
        if first != header:
            raise ValueError(f"{path.name}: the columns are different: {first}")
        lines += rest
    table = pd.read_csv(io.StringIO("\n".join(lines)), parse_dates=["time", "run_utc"])
    return table.set_index("run_utc").sort_index()
