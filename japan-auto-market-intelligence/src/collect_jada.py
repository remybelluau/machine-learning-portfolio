"""JADA: new passenger cars registered in Japan, by maker and fuel.

Kei cars are not included. Japanese cars built abroad are under "Imported".
JADA does not allow its data to be republished, so the result stays in
data/processed/local, which is not in Git.
"""

import re
import unicodedata
from pathlib import Path

import pandas as pd
from bs4 import BeautifulSoup

from config import JADA_PAGE, JAPAN, RAW_DIR
from download import DownloadError, download_once, get_page, source_name
from tidy import edition_month, observation, published_total

VEHICLE_CLASS = "passenger, without kei"
MAKERS = {
    "ダイハツ": "Daihatsu",
    "ホンダ": "Honda",
    "マツダ": "Mazda",
    "三菱": "Mitsubishi",
    "日産": "Nissan",
    "SUBARU": "Subaru",
    "スズキ": "Suzuki",
    "トヨタ": "Toyota",
    "いすゞ": "Isuzu",
    "日野": "Hino",
    "輸入車": "Imported",
}
FUELS = {
    "ガソリン": "petrol",
    "HV": "HEV",
    "PHV": "PHEV",
    "ディーゼル": "diesel",
    "EV": "BEV",
    "FCV": "FCEV",
    "その他": "other",  # mostly LPG
}
ALL_MAKERS = "乗用車計"


def _text(value) -> str:
    """Remove spaces and turn full-width letters (ＨＶ) into normal ones (HV)."""
    if not isinstance(value, str):
        return ""
    return re.sub(r"\s", "", unicodedata.normalize("NFKC", value))


def download() -> list[Path]:
    """Get the monthly figures of every year listed on the page."""
    soup = BeautifulSoup(get_page(JADA_PAGE) or "", "html.parser")
    found = 0
    for link in soup.find_all("a", href=True):
        title = re.match(r"燃料別登録台数統計\((\d{4})年1月", _text(link.get_text()))
        file = re.search(r"/files/libs/\d+/(\d+)\.xlsx", link["href"])
        if title and file:
            # The number in the link is the upload date: it tells releases apart.
            name = f"jada/jada-fuel-{title.group(1)}_{file.group(1)}.xlsx"
            download_once(f"https://www.jada.or.jp{file.group(0)}", name, "JADA")
            found += 1
    if not found:
        raise DownloadError(f"No Excel link found on {JADA_PAGE}.")
    return sorted((RAW_DIR / "jada").glob("jada-fuel-*.xlsx"))


def parse(path: Path) -> tuple[list[dict], list[dict]]:
    """Read the file of one year: one sheet per month."""
    name = source_name(path)
    edition = edition_month(path.stem.split("_")[1])
    rows, totals = [], []
    for title, sheet in pd.read_excel(path, sheet_name=None, header=None, engine="calamine").items():
        match = re.fullmatch(r"(\d{4})年(\d{1,2})月", _text(title))
        if not match:
            raise ValueError(f"Unexpected sheet {title} in {name}.")
        month = pd.Timestamp(int(match.group(1)), int(match.group(2)), 1)
        header = next(row for row in range(len(sheet)) if "ガソリン" in map(_text, sheet.iloc[row]))
        columns = {}
        for column, cell in enumerate(sheet.iloc[header]):
            fuel = FUELS.get(re.sub(r"\(.*\)", "", _text(cell)))
            if fuel and fuel not in columns:
                columns[fuel] = column
        if len(columns) != len(FUELS):
            raise ValueError(f"Missing fuels in {name}, sheet {title}: {sorted(columns)}.")
        for row in range(header + 1, len(sheet)):
            label = _text(sheet.iat[row, 0]) or _text(sheet.iat[row, 1])
            if label == ALL_MAKERS:
                for fuel, column in columns.items():
                    totals.append(published_total("All", month, fuel, sheet.iat[row, column], name))
            elif label in MAKERS:
                for fuel, column in columns.items():
                    rows.append(observation(
                        MAKERS[label], month, "registrations", JAPAN, sheet.iat[row, column],
                        edition, name, VEHICLE_CLASS, fuel))
            elif label and isinstance(sheet.iat[row, columns["petrol"]], (int, float)) \
                    and pd.notna(sheet.iat[row, columns["petrol"]]):
                raise ValueError(f"Unknown maker {label} in {name}, sheet {title}.")
    return rows, totals
