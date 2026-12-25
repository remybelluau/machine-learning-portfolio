"""Download the weather that really happened, only to judge the forecasts. No model may use it to forecast.

    python src/collect_observed.py

- ERA5, through Open-Meteo: hourly, same eight places as the forecasts. It is a reconstruction of past weather, not a
  thermometer. The ECMWF archive of Open-Meteo is not used: it comes from the same model as the forecasts.
- Japan Meteorological Agency (JMA): daily average temperature measured at three stations, to check ERA5 itself.
Development period only.
"""
import json
import re
import sys
import time
import urllib.parse
from pathlib import Path

import pandas as pd

from tepco import get
from weather import FIRST_DAY, POINTS, VARIABLES

FOLDER = Path(__file__).resolve().parents[1] / "data" / "raw" / "observed"
LAST_DAY = "2025-11-30"
ERA5 = "https://archive-api.open-meteo.com/v1/archive?"
JMA = "https://www.data.jma.go.jp/stats/etrn/view/daily_s1.php?prec_no={}&block_no={}&year={}&month={}&day=&view="
STATIONS = {"Tokyo": (44, 47662), "Yokohama": (46, 47670), "Utsunomiya": (41, 47615)}


def era5() -> pd.DataFrame:
    """One more day at the end: the radiation of 23:00 to 24:00 would be stamped the day after. It is not needed at night."""
    query = urllib.parse.urlencode({
        "latitude": ",".join(str(lat) for lat, _ in POINTS.values()), "longitude": ",".join(str(lon) for _, lon in POINTS.values()),
        "hourly": ",".join(VARIABLES), "models": "era5", "timezone": "Asia/Tokyo", "start_date": FIRST_DAY, "end_date": LAST_DAY})
    parts = []
    for point, place in zip(POINTS, json.loads(get(ERA5 + query)), strict=True):
        parts.append(pd.DataFrame(place["hourly"]).assign(point=point))
    return pd.concat(parts, ignore_index=True)


def read_station_page(page: str) -> dict[int, float]:
    """Day of the month -> average temperature. Marks such as ")" (nearly complete) are removed, "///" is empty."""
    if "気温" not in page:
        raise ValueError("Unknown page")
    result = {}
    for row in re.findall(r'<tr class="mtx"[^>]*>(.*?)</tr>', page, re.S):
        cells = [re.sub(r"<[^>]+>", "", cell).strip() for cell in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)]
        if len(cells) > 8 and cells[0].isdigit():
            number = re.match(r"-?\d+(\.\d+)?", cells[6])
            result[int(cells[0])] = float(number.group()) if number else float("nan")
    return result


def stations() -> pd.DataFrame:
    rows = []
    for name, (region, station) in STATIONS.items():
        for month in pd.period_range(FIRST_DAY, LAST_DAY, freq="M"):
            page = get(JMA.format(region, station, month.year, month.month)).decode("utf-8")
            values = read_station_page(page)
            if len(values) != month.days_in_month:
                raise ValueError(f"{name} {month}: {len(values)} days found")
            rows += [{"day": f"{month}-{day:02d}", "station": name, "temperature": value} for day, value in values.items()]
            time.sleep(1)  # be polite to the server
    return pd.DataFrame(rows)


def main() -> int:
    FOLDER.mkdir(parents=True, exist_ok=True)
    table = era5()
    expected = len(pd.date_range(FIRST_DAY, LAST_DAY)) * 24 * len(POINTS)
    print(f"ERA5: {len(table):,} rows of {expected:,}, {int(table[VARIABLES].isna().sum().sum())} empty values")
    table.to_csv(FOLDER / "era5.csv", index=False)
    measured = stations()
    print(f"JMA: {len(measured):,} days, {int(measured['temperature'].isna().sum())} empty")
    measured.to_csv(FOLDER / "jma_daily.csv", index=False)
    return int(len(table) != expected or table[VARIABLES].isna().any().any())


if __name__ == "__main__":
    sys.exit(main())
