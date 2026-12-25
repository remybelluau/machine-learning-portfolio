"""TEPCO's older files: hourly demand of the area, April 2016 to January 2024.

    python src/tepco_hourly.py      # download, then check

Source: https://www.tepco.co.jp/forecast/html/area_jukyu_p-j.html
The files stay in data/raw/, which is not in Git.
"""
import io
import sys
from pathlib import Path

import pandas as pd

from tepco import get, save

URL = "https://www.tepco.co.jp/forecast/html/images/area-{}.csv"
YEARS = range(2016, 2024)  # financial years, from April
FOLDER = Path(__file__).resolve().parents[1] / "data" / "raw" / "tepco_hourly"
FIRST, LAST = "2016-04-01 00:00", "2024-01-31 23:00"


COLUMNS = {"demand": 2, "solar": 8}


def read_year(path: Path, column: str = "demand") -> pd.Series:
    """Average of each hour in MW. The index is the START of the hour, Japan time."""
    raw = path.read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp932")
    lines = text.splitlines()
    if "万kWh" not in lines[0] or not lines[1].startswith("DATE,TIME,東京エリア需要"):
        raise ValueError(f"{path.name}: unknown format: {lines[0][:40]} / {lines[1][:40]}")
    number = COLUMNS[column]
    if column == "solar" and lines[2].split(",")[number] != "太陽光発電実績":
        raise ValueError(f"{path.name}: the solar column has moved")
    table = pd.read_csv(io.StringIO(text), skiprows=3, header=None, usecols=[0, 1, number], thousands=",").dropna()
    start = pd.to_datetime(table[0] + " " + table[1], format="%Y/%m/%d %H:%M")
    # 1 万kWh = 10,000 kWh. Used in one hour: an average of 10 MW.
    return pd.Series(table[number].to_numpy(float) * 10, pd.DatetimeIndex(start, name="start"), name=column)


def load(folder: Path = FOLDER, column: str = "demand") -> pd.Series:
    return pd.concat([read_year(folder / f"area-{year}.csv", column) for year in YEARS])


def problems(demand: pd.Series) -> dict:
    """Counts only."""
    index = demand.index
    return {"missing hours": len(pd.date_range(FIRST, LAST, freq="h").difference(index)),
            "duplicated hours": int(index.duplicated().sum()), "empty values": int(demand.isna().sum()),
            "outside 10,000 to 70,000 MW": int(((demand < 10_000) | (demand > 70_000)).sum()),
            "jumps above 8,000 MW in an hour": int((demand.diff().abs() > 8_000).sum())}


def main() -> int:
    FOLDER.mkdir(parents=True, exist_ok=True)
    now = pd.Timestamp.now(tz="Asia/Tokyo")
    for year in YEARS:
        save(FOLDER / f"area-{year}.csv", get(URL.format(year)), now)
    demand = load()
    found = problems(demand)
    print(f"{len(demand):,} hours, {demand.index.min()} to {demand.index.max()}", found)
    warning = "jumps above 8,000 MW in an hour"  # two hot mornings of August 2022, at 8:00: looked at, plausible
    return int(any(count for check, count in found.items() if check != warning))


if __name__ == "__main__":
    sys.exit(main())
