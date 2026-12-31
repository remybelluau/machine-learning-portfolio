"""Download the archived weather forecast of every day of the development period.

    python src/collect_weather.py
    python src/collect_weather.py --final-test    # the test year, only once docs/test_final.md is written

One small file per day in data/raw/weather/. Days already there are skipped, so the script can be
stopped and started again. The final test year is not downloaded before the models are frozen.
"""
import sys
import time
import urllib.error
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Event

import pandas as pd

import patient
import weather

FOLDER = Path(__file__).resolve().parents[1] / "data" / "raw" / "weather"
LAST_DAY = "2025-11-30"  # end of the development period
LAST_TEST_DAY = "2026-11-30"
PAUSE = 0.9  # seconds between two calls. Eight places count as eight calls, and the limit is 600 a minute


def save(day: pd.Timestamp) -> None:
    """Download one day. When Open-Meteo says "too many calls", wait as asked instead of insisting."""
    for _ in range(70):
        try:
            table = weather.forecast_for(day, fetch=patient.get)
            break
        except urllib.error.HTTPError as error:
            if error.code != 429:
                raise
            time.sleep(60)
    else:
        raise RuntimeError("Open-Meteo still refuses after 70 minutes. Start again later.")
    path = FOLDER / f"{day:%Y-%m-%d}.csv"
    partial = path.with_suffix(".part")
    table.assign(run_utc=weather.run_for(day)).to_csv(partial, index=False)
    partial.replace(path)  # a file is there only when it is complete


def collect(last_day) -> None:
    """Every day up to this one, except those already there.

    When a day fails after several tries, the days not started yet are given up: the server does not answer, and
    waiting for each of them takes an hour. The days already saved are kept for the next time.
    """
    FOLDER.mkdir(parents=True, exist_ok=True)
    days = pd.date_range(weather.FIRST_DAY, last_day)[::-1]  # most recent first
    todo = [day for day in days if not (FOLDER / f"{day:%Y-%m-%d}.csv").exists()]
    stop = Event()

    def save_unless_stopped(day):
        if stop.is_set():
            return
        try:
            save(day)
        except Exception:
            stop.set()
            raise

    with ThreadPoolExecutor(4) as pool:
        jobs = []
        for day in todo:
            if stop.is_set():
                break
            jobs.append(pool.submit(save_unless_stopped, day))
            time.sleep(PAUSE)
    if stop.is_set():
        print(f"Stopped: {sum((FOLDER / f'{day:%Y-%m-%d}.csv').exists() for day in days)} days of {len(days)} are there.", flush=True)
    for job in jobs:
        job.result()
    print(f"{len(todo)} days downloaded, {len(days)} days in total")


def main() -> int:
    collect(LAST_TEST_DAY if "--final-test" in sys.argv else LAST_DAY)
    return 0


if __name__ == "__main__":
    sys.exit(main())
