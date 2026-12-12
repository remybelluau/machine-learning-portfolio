"""Collect what visitors spend, what they did and what they want to do next time.

Usage: python src/collect_consumption.py

Source: Japan Tourism Agency, Inbound Consumption Trend Survey (interviews at
airports, about 30,000 a year), reference tables 2 and 3.

Outputs:
    spending_by_country.csv    year, country, item, yen_per_visitor
    activities_by_country.csv  year, country, activity, did, satisfied, wants_next (%), answers
"""

import pandas as pd

from config import (
    ACTIVITIES_FILE,
    CONSUMPTION_FILES,
    MLIT_FILE_URL,
    RAW_DIR,
    SPENDING_FILE,
    SURVEY_COUNTRIES,
)
from download import download_once

ALL = "All countries"
SPENDING_ITEMS = {
    "全体": "Whole trip",
    "宿泊費": "Accommodation",
    "飲食費": "Food and drink",
    "交通費": "Transport",
    "娯楽等サービス費": "Leisure",
    "現地ツアー・観光ガイド": "Tours and guides",  # part of Leisure
    "買物代": "Shopping",
}
# First words of each answer: the end of the wording changes between years.
ACTIVITIES = {
    "日本食を食べること": "Japanese food",
    "日本の酒を飲むこと": "Sake and shochu",
    "旅館に宿泊": "Stay in a ryokan",
    "温泉入浴": "Hot springs",
    "自然・景勝地観光": "Nature and scenery",
    "繁華街の街歩き": "City walks",
    "ショッピング": "Shopping",
    "美術館・博物館": "Museums, zoos, aquariums",
    "テーマパーク": "Theme parks",
    "スキー・スノーボード": "Ski and snowboard",
    "その他スポーツ": "Other sports",
    "舞台・音楽鑑賞": "Theatre and concerts",
    "スポーツ観戦": "Watching sports (sumo, football)",
    "自然体験ツアー": "Nature tours, rural stays",
    "四季の体感": "Seasons (blossoms, autumn leaves, snow)",
    "映画・アニメ縁の地を訪問": "Film and anime locations",
    "日本の歴史・伝統文化体験": "History and traditional culture",
    "日本の日常生活体験": "Everyday life in Japan",
    "日本のポップカルチャーを楽しむ": "Pop culture",
    "治療・": "Medical care",
}
# "訪日前に" (expectations before the trip) was only asked in 2019: not kept.
QUESTIONS = {"今回したこと": "did", "今回した人の": "satisfied", "次回したいこと": "wants_next", "訪日前に": None}
ANSWERS_LABEL = "回答者数および選択率延べ合計"


def clean(value) -> str:
    """Text of a cell without spaces or line breaks."""
    return "".join(str(value).split())


def find_countries(table: pd.DataFrame) -> dict[str, int]:
    """Country -> its first column (answers or yen); the percentage is next."""
    for _, line in table.iloc[:8].iterrows():
        labels = {clean(label): column for column, label in line.items()}
        if "フランス" in labels:
            overall = next(column for label, column in labels.items() if label.startswith("全国籍"))
            return {ALL: overall, **{name: labels[label] for label, name in SURVEY_COUNTRIES.items()}}
    raise ValueError("Row of countries not found")


def read_spending(table: pd.DataFrame) -> pd.DataFrame:
    """Average spending per visitor and trip, package tours included."""
    countries = find_countries(table)
    rows, found = [], set()
    for _, line in table.iterrows():
        labels = {clean(line[column]).split("【")[0] for column in range(4) if column < countries[ALL]}
        for label in labels & (SPENDING_ITEMS.keys() - found):
            found.add(label)
            rows += [(name, SPENDING_ITEMS[label], float(line[column])) for name, column in countries.items()]
    if missing := SPENDING_ITEMS.keys() - found:
        raise ValueError(f"Spending items not found: {missing}")
    return pd.DataFrame(rows, columns=["country", "item", "yen_per_visitor"])


def read_activities(table: pd.DataFrame) -> pd.DataFrame:
    """Share of visitors who did, liked and want to do each activity."""
    countries = find_countries(table)
    rows, question, answers = [], None, {}
    for _, line in table.iterrows():
        texts = [clean(line[column]) for column in range(countries[ALL])]
        for text in texts:
            for label, name in QUESTIONS.items():
                if text.startswith(label):
                    question = name
        if question is None:
            continue
        if ANSWERS_LABEL in texts:
            if question == "wants_next":
                answers = {name: int(line[column]) for name, column in countries.items()}
                break
            continue
        label = next((start for start in ACTIVITIES for text in texts if text.startswith(start)), None)
        if label:
            for name, column in countries.items():
                rows.append((name, ACTIVITIES[label], question, float(line[column + 1])))
    long = pd.DataFrame(rows, columns=["country", "activity", "question", "share"])
    wide = long.pivot(index=["country", "activity"], columns="question", values="share").reset_index()
    if len(wide) != len(countries) * len(ACTIVITIES) or wide.isna().any().any():
        missing = set(ACTIVITIES.values()) - set(wide["activity"])
        raise ValueError(f"Incomplete activity table: {missing or wide[wide.isna().any(axis=1)]}")
    return wide.assign(answers=wide["country"].map(answers)).rename_axis(columns=None)


def collect_consumption() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Download every year and save the two tables."""
    spending, activities = [], []
    for year, name in CONSUMPTION_FILES.items():
        path = download_once(MLIT_FILE_URL.format(name=name), RAW_DIR / f"consumption_{year}.xls")
        excel = pd.ExcelFile(path)
        spending.append(read_spending(excel.parse("参考2", header=None)).assign(year=year))
        activities.append(read_activities(excel.parse("参考3", header=None)).assign(year=year))
    spending = pd.concat(spending)[["year", "country", "item", "yen_per_visitor"]].round(0)
    activities = pd.concat(activities)[["year", "country", "activity", "did", "satisfied", "wants_next", "answers"]]
    spending.to_csv(SPENDING_FILE, index=False)
    activities.round(1).to_csv(ACTIVITIES_FILE, index=False)
    print(f"{len(spending)} rows -> {SPENDING_FILE}\n{len(activities)} rows -> {ACTIVITIES_FILE}")
    return spending, activities


if __name__ == "__main__":
    collect_consumption()
