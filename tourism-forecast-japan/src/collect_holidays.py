"""Build monthly holiday variables for the countries of the forecast groups.

Usage: python src/collect_holidays.py   (after clean_jnto.py)

Output columns:
    date                 first day of the month
    country              English name
    public_holidays      public holidays falling on a weekday
    easter_days          days within the two weeks ending on Easter Monday
    school_holiday_days  weekdays of school holidays (empty = unknown, not zero)

School holiday sources:
    France     official calendar, average of zones A, B and C
    Australia  New South Wales (Sydney) calendar, used as a proxy
    Canada     Ontario (Toronto), used as a proxy: dates set by Regulation 304
    United States, United Kingdom: no complete official source, left empty

These are planned calendars: COVID school closures are not included.
"""

import html
import json
import re
from pathlib import Path

import holidays
import numpy as np
import pandas as pd
import requests
from dateutil.easter import easter

from config import (
    FRANCE_SCHOOL_RAW_FILE,
    FRANCE_SCHOOL_START,
    FRANCE_SCHOOL_URL,
    HOLIDAY_COUNTRIES,
    HOLIDAYS_CLEAN_FILE,
    HORIZON,
    JNTO_CLEAN_FILE,
    NSW_HISTORY_PAGE,
    NSW_SCHOOL_RAW_FILE,
    NSW_SCHOOL_START,
    NSW_SCHOOL_URL,
    START_DATE,
)



def list_months() -> pd.DatetimeIndex:
    """Months of the table: up to December of the last year to forecast."""
    last_arrivals = pd.read_csv(JNTO_CLEAN_FILE, usecols=["date"], parse_dates=["date"])["date"].max()
    last_year = (last_arrivals + pd.DateOffset(months=HORIZON)).year
    return pd.date_range(START_DATE, f"{last_year}-12-01", freq="MS", name="date")


MONTHS = list_months()
YEARS = range(MONTHS[0].year, MONTHS[-1].year + 1)
EASTER_WINDOW_DAYS = 14


def count_by_month(days: pd.DatetimeIndex, weekdays_only: bool = True) -> pd.Series:
    """Count distinct days per month, with 0 for the months without any."""
    days = pd.DatetimeIndex(days).unique()
    if weekdays_only:
        days = days[days.day_of_week < 5]
    counts = pd.Series(1, index=days.to_period("M").to_timestamp()).groupby(level=0).sum()
    return counts.reindex(MONTHS, fill_value=0)


def join_periods(periods: list[tuple[pd.Timestamp, pd.Timestamp]]) -> pd.DatetimeIndex:
    """List every day of several (first day, last day) periods."""
    days = [day for first, last in periods for day in pd.date_range(first, last)]
    return pd.DatetimeIndex(days)


# --- Public holidays and Easter ----------------------------------------------
def count_public_holidays(code: str, region: str | None) -> pd.Series:
    """Public holidays on a weekday, including days moved from a weekend."""
    calendar = holidays.country_holidays(code, subdiv=region, years=YEARS)
    return count_by_month(pd.to_datetime(sorted(calendar)))


def count_easter_days() -> pd.Series:
    """Days of each month within the two weeks ending on Easter Monday."""
    mondays = [pd.Timestamp(easter(year)) + pd.Timedelta(days=1) for year in YEARS]
    window = pd.Timedelta(days=EASTER_WINDOW_DAYS - 1)
    return count_by_month(join_periods([(m - window, m) for m in mondays]), weekdays_only=False)


# --- School holidays ---------------------------------------------------------
def count_france_school_days() -> pd.Series:
    """Average of zones A, B and C (mainland France)."""
    response = requests.get(FRANCE_SCHOOL_URL, timeout=120)
    response.raise_for_status()
    FRANCE_SCHOOL_RAW_FILE.parent.mkdir(parents=True, exist_ok=True)
    FRANCE_SCHOOL_RAW_FILE.write_bytes(response.content)

    df = pd.DataFrame(json.loads(response.content))
    df = df[df["zones"].isin(["Zone A", "Zone B", "Zone C"])]
    df = df[~df["population"].str.startswith("Enseignants")]  # pupils only
    for column in ("start_date", "end_date"):
        local = pd.to_datetime(df[column], utc=True).dt.tz_convert("Europe/Paris")
        df[column] = local.dt.tz_localize(None).dt.normalize()
    # end_date is the day pupils go back, except for one-day breaks.
    df["last_day"] = np.maximum(df["end_date"] - pd.Timedelta(days=1), df["start_date"])

    by_academy = {
        key: count_by_month(join_periods(list(zip(group["start_date"], group["last_day"]))))
        for key, group in df.groupby(["zones", "location"])
    }
    # Median inside a zone (ignores a local exception), then mean of the zones.
    zones = pd.DataFrame(by_academy).T.groupby(level=0).median().T
    counts = zones.mean(axis=1)

    # The end of the latest summer is not published yet: only its first day is
    # in the file ("Début des Vacances d'Été"). From there, the months are unknown.
    has_summer = df.loc[df["description"] == "Vacances d'Été", "annee_scolaire"]
    unknown = df[df["description"].str.startswith("Début") & ~df["annee_scolaire"].isin(has_summer)]
    end = min([unknown["start_date"].min(), df["last_day"].max()] if len(unknown) else [df["last_day"].max()])
    covered = counts[(counts.index >= FRANCE_SCHOOL_START) & (counts.index < end.to_period("M").to_timestamp())]
    summer = covered[covered.index.month.isin([7, 8])]
    if (summer < 15).any():
        raise ValueError(f"French summer holidays look incomplete:\n{summer}")
    return covered


def parse_nsw_date(text: str, default_year: int) -> pd.Timestamp:
    """Read 'Monday 14 April' or 'Monday 14 April 2025' and check the weekday."""
    weekday, day, month, year = re.fullmatch(r"(\w+) (\d+) (\w+)(?: (\d{4}))?", text).groups()
    date = pd.to_datetime(f"{day} {month} {year or default_year}", format="%d %B %Y")
    if date.day_name() != weekday:
        raise ValueError(f"{text} {default_year}: expected {weekday}, got {date.day_name()}")
    return date


def download_nsw_page(url: str, raw_file: Path) -> str:
    """Save a New South Wales page and return its text without HTML tags."""
    response = requests.get(url, timeout=60)
    response.raise_for_status()
    raw_file.parent.mkdir(parents=True, exist_ok=True)
    raw_file.write_bytes(response.content)
    text = re.sub(r"<[^>]+>", " ", html.unescape(response.content.decode("utf-8")))
    return re.sub(r"\s+", " ", text)


def find_nsw_holidays(text: str, pattern: str, year: int) -> list[tuple]:
    """Return the (first day, last day) of the 4 holidays starting in a year."""
    found = {}
    for season, first, last in re.findall(pattern, text):
        # Summer holidays end in the following year.
        last_year = year + 1 if season == "Summer" else year
        period = (parse_nsw_date(first, year), parse_nsw_date(last, last_year))
        # Sydney (Eastern division) always comes first on the page.
        if period[0].year == year and season not in found:
            found[season] = period
    if len(found) != 4:
        raise ValueError(f"NSW {year}: found {sorted(found)} instead of 4 holidays")
    return list(found.values())


def count_nsw_school_days() -> pd.Series:
    """New South Wales public schools, Eastern division (Sydney)."""
    date = r"[A-Z][a-z]+day \d+ [A-Z][a-z]+(?: \d{4})?"
    season = r"(Autumn|Winter|Spring|Summer)"
    history_pattern = (
        rf"{season} school holidays\W*(?:\(?Eastern(?: division)?\)?)?\W*"
        rf"({date}) (?:to|-|–) ({date})"
    )
    year_page_pattern = rf"{season}(?: \d{{4}}\W+\d{{2}})? ?: ({date}) to ({date})"

    # One page holds past and future years...
    text = download_nsw_page(f"{NSW_SCHOOL_URL}/{NSW_HISTORY_PAGE}", NSW_SCHOOL_RAW_FILE)
    parts = re.split(r"(\d{4}) NSW term dates and school holidays", text)
    sections = dict(zip(map(int, parts[1::2]), parts[2::2]))

    periods = []
    for year in range(pd.Timestamp(NSW_SCHOOL_START).year, MONTHS[-1].year + 1):
        if year in sections:
            periods += find_nsw_holidays(sections[year], history_pattern, year)
        else:
            # ...but the current year has its own page.
            raw_file = NSW_SCHOOL_RAW_FILE.with_stem(f"{NSW_SCHOOL_RAW_FILE.stem}_{year}")
            page = download_nsw_page(f"{NSW_SCHOOL_URL}/{year}", raw_file)
            periods += find_nsw_holidays(page, year_page_pattern, year)
    return count_by_month(join_periods(periods))[NSW_SCHOOL_START:]

def count_ontario_school_days() -> pd.Series:
    """Ontario: breaks computed from Regulation 304, section 2.

    https://www.ontario.ca/laws/regulation/900304
    The school year runs from 1 September to 30 June: July and August are off.
    """

    def monday_after_previous_friday(date: pd.Timestamp) -> pd.Timestamp:
        """Monday following the Friday that precedes the date."""
        friday = date - pd.Timedelta(days=(date.day_of_week - 4) % 7 or 7)
        return friday + pd.Timedelta(days=3)

    periods = []
    for year in range(YEARS[0] - 1, YEARS[-1] + 1):
        periods.append((pd.Timestamp(year, 7, 1), pd.Timestamp(year, 8, 31)))

        # Christmas: 14 days; later start when 21 December is a Thursday or Friday.
        december_21 = pd.Timestamp(year, 12, 21)
        if december_21.day_of_week in (3, 4):
            start = december_21 + pd.Timedelta(days=7 - december_21.day_of_week)
        else:
            start = monday_after_previous_friday(december_21)
        periods.append((start, start + pd.Timedelta(days=13)))

        # March break: 5 days, moved to 12-16 April in 2021 (COVID).
        start = monday_after_previous_friday(pd.Timestamp(year, 3, 14))
        if year == 2021:
            start = pd.Timestamp(2021, 4, 12)
        periods.append((start, start + pd.Timedelta(days=4)))
    return count_by_month(join_periods(periods))


def collect_holidays() -> pd.DataFrame:
    """Build the table for every country and save it."""
    school_days = {
        "France": count_france_school_days(),
        "Australia": count_nsw_school_days(),
        "Canada": count_ontario_school_days(),
    }
    easter_days = count_easter_days()
    tables = []
    for country, (code, region) in HOLIDAY_COUNTRIES.items():
        table = pd.DataFrame(
            {
                "country": country,
                "public_holidays": count_public_holidays(code, region),
                "easter_days": easter_days,
            }
        )
        # Months outside the official calendar stay empty.
        school = school_days.get(country, pd.Series(dtype=float))
        table["school_holiday_days"] = school.reindex(MONTHS).round(2)
        tables.append(table)

    df = pd.concat(tables).reset_index()
    HOLIDAYS_CLEAN_FILE.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(HOLIDAYS_CLEAN_FILE, index=False)
    print(f"{len(df):,} rows to {df['date'].max():%Y-%m} -> {HOLIDAYS_CLEAN_FILE}")
    return df


if __name__ == "__main__":
    collect_holidays()
