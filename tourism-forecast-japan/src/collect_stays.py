"""Collect the nights spent in each prefecture, by nationality and month.

Usage: python src/collect_stays.py

Source: Japan Tourism Agency, Accommodation Travel Statistics Survey,
reference table 1.

Output: date, prefecture_code, prefecture, country, nights, is_uncertain, survey
    is_uncertain  the agency gives a standard error of 30% or more
    survey        "to 2025": hotels with 10 employees or more
                  "from 2026": new method, not comparable
"""

import pandas as pd

from config import (
    MLIT_FILE_URL,
    RAW_DIR,
    STAYS_FILE,
    STAYS_MONTH_FILES,
    STAYS_YEAR_FILES,
    SURVEY_COUNTRIES,
    SURVEY_SPELLINGS,
)
from download import download_once

PREFECTURES = [
    "Hokkaido", "Aomori", "Iwate", "Miyagi", "Akita", "Yamagata", "Fukushima", "Ibaraki", "Tochigi", "Gunma",
    "Saitama", "Chiba", "Tokyo", "Kanagawa", "Niigata", "Toyama", "Ishikawa", "Fukui", "Yamanashi", "Nagano",
    "Gifu", "Shizuoka", "Aichi", "Mie", "Shiga", "Kyoto", "Osaka", "Hyogo", "Nara", "Wakayama", "Tottori",
    "Shimane", "Okayama", "Hiroshima", "Yamaguchi", "Tokushima", "Kagawa", "Ehime", "Kochi", "Fukuoka", "Saga",
    "Nagasaki", "Kumamoto", "Oita", "Miyazaki", "Kagoshima", "Okinawa",
]  # in the official order: the first one has the code 01
# First two characters of the Japanese names, same order: used to check each row.
PREFECTURE_CHECK = (
    "北海 青森 岩手 宮城 秋田 山形 福島 茨城 栃木 群馬 埼玉 千葉 東京 神奈 新潟 富山 石川 福井 山梨 長野 "
    "岐阜 静岡 愛知 三重 滋賀 京都 大阪 兵庫 奈良 和歌 鳥取 島根 岡山 広島 山口 徳島 香川 愛媛 高知 福岡 佐賀 "
    "長崎 熊本 大分 宮崎 鹿児 沖縄"
).split()
TOTAL = "All Japan"
HEADER_ROW = 4
TOTAL_ROW = 6


def read_table(excel: pd.ExcelFile, sheet: str) -> pd.DataFrame:
    """One sheet (one month) as one row per prefecture and country."""
    table = excel.parse(sheet, header=None)
    labels = {column: str(label).strip() for column, label in table.iloc[HEADER_ROW].items()}
    header = {SURVEY_SPELLINGS.get(label, label): column for column, label in labels.items()}
    rows = []
    for position, name in enumerate([TOTAL, *PREFECTURES]):
        line = table.iloc[TOTAL_ROW + position]
        code = f"{position:02d}"
        if position and PREFECTURE_CHECK[position - 1] not in str(line[0]):
            raise ValueError(f"{sheet}: expected {name}, found {line[0]}")
        for label, country in SURVEY_COUNTRIES.items():
            text = str(line[header[label]]).strip()
            nights = 0 if text in {"-", "－", "nan"} else float(text.replace("*", "").replace(",", ""))
            rows.append((code, name, country, int(nights), "*" in text))
    return pd.DataFrame(rows, columns=["prefecture_code", "prefecture", "country", "nights", "is_uncertain"])


def collect_stays() -> pd.DataFrame:
    """Download every file and save one tidy table."""
    months = []
    for year, name in STAYS_YEAR_FILES.items():
        path = download_once(MLIT_FILE_URL.format(name=name), RAW_DIR / f"stays_{year}.xlsx")
        excel = pd.ExcelFile(path)
        for month in range(1, 13):
            table = read_table(excel, f"参考第1表({month}月)")
            months.append(table.assign(date=pd.Timestamp(year, month, 1), survey="to 2025"))
    for label, name in STAYS_MONTH_FILES.items():
        path = download_once(MLIT_FILE_URL.format(name=name), RAW_DIR / f"stays_{label}.xlsx")
        date = pd.Timestamp(f"{label}-01")
        table = read_table(pd.ExcelFile(path), f"参考第1表({date.month}月)")
        months.append(table.assign(date=date, survey="from 2026"))

    stays = pd.concat(months, ignore_index=True)
    stays = stays[["date", "prefecture_code", "prefecture", "country", "nights", "is_uncertain", "survey"]]
    stays.to_csv(STAYS_FILE, index=False)
    print(f"{len(stays):,} rows, {stays['date'].min():%Y-%m} to {stays['date'].max():%Y-%m} -> {STAYS_FILE}")
    return stays


if __name__ == "__main__":
    collect_stays()
