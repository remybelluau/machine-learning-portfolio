"""Collect the areas visited and activities done in Tokyo, by age and country.

Usage: python src/collect_tokyo_survey.py

Source: Tokyo Metropolitan Government, Survey on Behavioral Characteristics of
Foreign Tourists by Country/Region (individual answers, not weighted).

Output: year, country, age, topic ("area" or "activity"), item, yes, answers
Only counts are saved, so that groups and years can be added up.
"""

import re
import zipfile

import pandas as pd

from config import SURVEY_COUNTRIES, TOKYO_SURVEY_FILE, TOKYO_SURVEY_RAW_FILE, TOKYO_SURVEY_URL, TOKYO_SURVEY_YEARS
from download import download_once

AGE_LIMITS, AGE_LABELS = [14, 29, 44, 120], ["15-29", "30-44", "45+"]
COUNTRY_NAMES = {"U.S.": "United States", "U.K.": "United Kingdom"}
TOPICS = {"area": ("G2_Destination", "Destination "), "activity": ("G1-1_Activity", "Activity ")}
# The wording changes from year to year: first words of the question -> one name.
# Two questions with the same name are merged (yes to one = yes).
ACTIVITY_NAMES = {
    "Enjoying Japanese food": "Japanese food",
    "Electronics shopping": "Electronics shopping",
    "Shopping for clothes": "Clothes shopping",
    "Shopping for daily": "Cosmetics, food and sweets shopping",
    "Viewing/experiencing traditional culture": "Traditional culture",
    "Viewing traditional culture": "Traditional culture",
    "Experiencing traditional culture": "Traditional culture",
    "Viewing traditional architec": "Temples and old townscapes",
    "Visiting traditional architec": "Temples and old townscapes",
    "Exploring high-rise": "Modern townscapes",
    "Exploring art galleries": "Museums and galleries",
    "Exploring waterfronts": "Waterfront",
    "Enjoying the waterfront": "Waterfront",
    "Feeling nature": "Nature",
    "Enjoying nature": "Nature",
    "Playing at indoor amusement": "Game centres and karaoke",
    "Playing and watching sports": "Sports",
    "Playing sports": "Sports",
    "Watching sports": "Sports",
    "Spa, esthetic": "Spa",
    "Enjoying spa": "Spa",
    "Enjoying nightlife": "Nightlife",
    "Enjoying night views": "Night views",
}


def read_labels(codebook: pd.ExcelFile, sheet: str) -> dict[pd.Period, dict[int, str]]:
    """Meaning of each code, month by month (the codes change over time)."""
    table = codebook.parse(sheet, header=None)
    labels = {}
    for column in table.columns[1:]:
        title = str(table.loc[0, column])
        if not (dates := re.fullmatch(r"(\w+ \d{4}) to (\w+ \d{4})", title.strip())):
            continue
        codes = table.loc[1:, [0, column]].dropna()
        meaning = {int(code): str(text).strip() for code, text in codes.to_numpy()}
        for month in pd.period_range(dates[1], dates[2], freq="M"):
            labels[month] = meaning
    return labels


def read_months(dates: pd.Series) -> pd.Series:
    """Month of each answer. Some dates are stored as Excel day numbers."""
    numbers = pd.to_numeric(dates, errors="coerce").where(dates.map(lambda value: isinstance(value, (int, float))))
    from_numbers = pd.to_datetime(numbers, unit="D", origin="1899-12-30")
    from_text = pd.to_datetime(dates.where(numbers.isna()), format="mixed")
    months = from_numbers.fillna(from_text)
    if months.isna().any():
        raise ValueError(f"{months.isna().sum()} dates cannot be read")
    return months.dt.to_period("M")


def name_item(topic: str, text: str) -> str | None:
    """Common name of an area or activity; None when it is not kept."""
    if topic == "area":
        return None if text == "Other" else text
    return next((name for start, name in ACTIVITY_NAMES.items() if text.startswith(start)), None)


def count_answers(answers: pd.DataFrame, labels: dict, topic: str, prefix: str) -> pd.DataFrame:
    """Number of "yes" and of answers, by country and age."""
    columns = [column for column in answers if re.fullmatch(prefix + r"\d+", str(column))]
    answers = answers[answers[columns].notna().any(axis=1)]
    keys = ["country", "age"]
    counts = []
    # One block per version of the questionnaire.
    version = answers["month"].map(lambda month: tuple(sorted(labels[month].items())))
    for meaning, block in answers.groupby(version, sort=False):
        items = {}
        for column in columns:
            name = name_item(topic, dict(meaning).get(int(column.removeprefix(prefix)), "Other"))
            if name:
                items.setdefault(name, []).append(column)
        yes = pd.DataFrame({name: block[same].eq(1).any(axis=1) for name, same in items.items()})
        grouped = yes.groupby([block[key] for key in keys])
        total = grouped.size()
        long = grouped.sum().rename_axis(columns="item").stack().rename("yes").reset_index()
        counts.append(long.merge(total.rename("answers").reset_index(), on=keys))
    return pd.concat(counts).groupby([*keys, "item"], as_index=False).sum()


def collect_tokyo_survey() -> pd.DataFrame:
    """Download the archive and save the counts."""
    archive = zipfile.ZipFile(download_once(TOKYO_SURVEY_URL, TOKYO_SURVEY_RAW_FILE))
    files = archive.namelist()
    codebook = pd.ExcelFile(archive.open(next(name for name in files if "master" in name)))
    nationalities = read_labels(codebook, "A1_Country of Origin")
    tables = []
    for year in TOKYO_SURVEY_YEARS:
        answers = pd.read_excel(archive.open(next(name for name in files if f"【{year}】" in name)))
        # The date is the first column; its title changes every year.
        answers["month"] = read_months(answers.iloc[:, 0])
        # The file of 2016 also holds answers of 2015.
        answers = answers[answers["month"].dt.year == year].reset_index(drop=True)
        names = [nationalities[month].get(code) for month, code in zip(answers["month"], answers["Nationality"])]
        answers["country"] = pd.Series(names, index=answers.index).replace(COUNTRY_NAMES)
        answers["age"] = pd.cut(answers["Age"], AGE_LIMITS, labels=AGE_LABELS).astype(object).fillna("unknown")
        answers = answers[answers["country"].isin(SURVEY_COUNTRIES.values())]
        for topic, (sheet, prefix) in TOPICS.items():
            counts = count_answers(answers, read_labels(codebook, sheet), topic, prefix)
            tables.append(counts.assign(year=year, topic=topic))
    survey = pd.concat(tables)[["year", "country", "age", "topic", "item", "yes", "answers"]]
    survey.to_csv(TOKYO_SURVEY_FILE, index=False)
    print(f"{len(survey):,} rows -> {TOKYO_SURVEY_FILE}")
    return survey


if __name__ == "__main__":
    collect_tokyo_survey()
