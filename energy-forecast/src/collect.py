"""Download the TEPCO files, sample the weather archive, check everything, write the report.

    python src/collect.py               # download, then check
    python src/collect.py --offline     # check the files already in data/raw/

The report holds counts only: no TEPCO figure is written in data/processed/.
Stops with an error if the data must not be used.
"""
import argparse
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

import quality
import tepco
import weather

PROJECT = Path(__file__).resolve().parents[1]
RAW, OUT = PROJECT / "data" / "raw", PROJECT / "data" / "processed"


def sample_weather(last_day: pd.Timestamp) -> pd.DataFrame:
    """Is the archive complete? One day a month, at every point. Counts only."""
    def check(day):
        table = weather.forecast_for(day)
        return {"day": f"{day:%Y-%m-%d}", "run_utc": f"{weather.run_for(day):%Y-%m-%d %H:%M}",
                "rows": len(table), "expected_rows": 24 * len(weather.POINTS),
                "empty_values": int(table[weather.VARIABLES].isna().sum().sum())}

    days = pd.date_range(weather.FIRST_DAY, last_day, freq=pd.DateOffset(months=1))
    with ThreadPoolExecutor(4) as pool:  # far below the limit of 600 calls a minute
        return pd.DataFrame(pool.map(check, days))


def main() -> int:
    options = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    options.add_argument("--offline", action="store_true", help="use the files already in data/raw/")
    offline = options.parse_args().offline
    today = pd.Timestamp.now(tz="Asia/Tokyo").tz_localize(None).normalize()
    OUT.mkdir(parents=True, exist_ok=True)

    bad_weather = False
    if not offline:
        with ThreadPoolExecutor(2) as pool:  # two different servers: no need to wait for one another
            files = pool.submit(tepco.download, RAW / "tepco", f"{today:%Y-%m}")
            archive = pool.submit(sample_weather, today)
            log, sample = files.result(), archive.result()
        log.to_csv(OUT / "downloads.csv", index=False)
        print("TEPCO files:", log["status"].value_counts().to_dict())
        sample.to_csv(OUT / "weather_sample.csv", index=False)
        bad_weather = bool(((sample["rows"] != sample["expected_rows"]) | (sample["empty_values"] > 0)).any())
        print(f"Weather archive: {len(sample)} days sampled,", "INCOMPLETE" if bad_weather else "complete")

    table = tepco.load(RAW / "tepco")
    # Today is not finished: check up to last midnight, or to the end of the files when offline.
    end = min(today, table.index.max().normalize() + pd.Timedelta(days=1))
    result = quality.report(table, end)
    result.to_csv(OUT / "quality_report.csv", index=False)
    found = result[result["count"] > 0]
    print(f"{int((table.index < end).sum()):,} half-hours checked, until {end:%Y-%m-%d} (excluded)")
    print(found.to_string(index=False) if len(found) else "No problem found.")
    return int(bad_weather or (found["level"] == "error").any())


if __name__ == "__main__":
    sys.exit(main())
