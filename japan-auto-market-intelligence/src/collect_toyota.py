"""Toyota: monthly production, sales in Japan and exports (Lexus included).

Daihatsu and Hino are left out: Toyota stopped publishing Hino in April 2026,
so the group total is not comparable over time.
"""

import re
from pathlib import Path
from urllib.parse import urljoin

import pandas as pd

from config import CHINA, EUROPE, JAPAN, NORTH_AMERICA, RAW_DIR, REST
from config import TOYOTA_HISTORY_EDITION, TOYOTA_HISTORY_URL, TOYOTA_PAGE
from download import DownloadError, download_once, get_page, source_name
from tidy import edition_month, observation, parse_month, published_total, to_units

MAKER = "Toyota"
PUBLISHER = "Toyota Motor Corporation"
MONTHS_TO_TRY = 4


def download() -> list[Path]:
    """Get the history file and the latest monthly file."""
    download_once(TOYOTA_HISTORY_URL, f"toyota/toyota_{TOYOTA_HISTORY_EDITION}.xls", PUBLISHER)
    this_month = pd.Timestamp.today().to_period("M")
    for back in range(1, MONTHS_TO_TRY + 1):
        month = (this_month - back).strftime("%Y%m")
        page_url = TOYOTA_PAGE.format(month=month)
        page = get_page(page_url)
        link = re.search(r'"([^"]+\.xlsx?)"', page) if page else None
        if link:
            url = urljoin(page_url, link.group(1))
            download_once(url, f"toyota/toyota_{month}{Path(url).suffix}", PUBLISHER)
            return sorted((RAW_DIR / "toyota").glob("toyota_*.xls*"))
    raise DownloadError(f"No Toyota Excel file found in the last {MONTHS_TO_TRY} months.")


def _month_columns(sheet: pd.DataFrame, edition: pd.Timestamp) -> dict[pd.Timestamp, int]:
    """Find the column of each month. Columns of future months are ignored."""
    best = {}
    for row in range(min(8, len(sheet))):
        found = {}
        for column in range(sheet.shape[1]):
            month = parse_month(sheet.iat[row, column])
            if month is not None and month <= edition:
                found[month] = column
        if len(found) > len(best):
            best = found
    if not best:
        raise ValueError("No month found: the layout of the Toyota file has changed.")
    return best


def _label(sheet: pd.DataFrame, row: int) -> str:
    """Text at the start of a row, without spaces."""
    cells = [sheet.iat[row, column] for column in range(min(5, sheet.shape[1]))]
    return re.sub(r"\s", "", "".join(cell for cell in cells if isinstance(cell, str)))


def _find_row(sheet: pd.DataFrame, *words: str, exact: bool = False) -> int:
    """First row whose label contains (or is exactly) one of the words."""
    for row in range(len(sheet)):
        label = _label(sheet, row)
        if label in words if exact else any(word in label for word in words):
            return row
    raise ValueError(f"No row found for {words}: the layout of the Toyota file has changed.")


def _find_sheet(sheets: dict, *starts: str) -> pd.DataFrame:
    """Sheet whose name starts with, or is, one of the words."""
    for name, sheet in sheets.items():
        if name in starts or any(name.startswith(start) for start in starts if " " in start):
            return sheet
    raise ValueError(f"No sheet found for {starts}: the layout of the Toyota file has changed.")


def parse(path: Path) -> tuple[list[dict], list[dict]]:
    """Read one Toyota file, in the old or the recent layout."""
    sheets = pd.read_excel(path, sheet_name=None, header=None, engine="calamine")
    edition = edition_month(path.stem.split("_")[1])
    name = source_name(path)
    rows, totals = [], []

    # Sales in Japan: the Toyota block comes first, before Daihatsu and Hino.
    sheet = _find_sheet(sheets, "販売_Sales", "Sales")
    sales_row = _find_row(sheet, "SalesinsideofJapan")
    for month, column in _month_columns(sheet, edition).items():
        rows.append(observation(MAKER, month, "sales", JAPAN, sheet.iat[sales_row, column], edition, name))

    # Production by country.
    sheet = _find_sheet(sheets, "Production by country")
    line = {
        "total": _find_row(sheet, "Worldwideproduction"),
        "japan": _find_row(sheet, "日本/Japan", "Japan", exact=True),
        "north_america": _find_row(sheet, "NorthAmerica"),
        "latin_america": _find_row(sheet, "LatinAmerica", "中南米"),
        "europe": _find_row(sheet, "Europe", "欧州"),
        "asia": _find_row(sheet, "Asia", "アジア"),
        "china": _find_row(sheet, "China"),
        "oceania": _find_row(sheet, "Australia"),
        "africa": _find_row(sheet, "Africa"),
    }
    for month, column in _month_columns(sheet, edition).items():
        value = {key: to_units(sheet.iat[row, column]) for key, row in line.items()}
        regions = {
            JAPAN: value["japan"],
            NORTH_AMERICA: value["north_america"],
            EUROPE: value["europe"],
            CHINA: value["china"],
            REST: value["latin_america"] + value["asia"] - value["china"] + value["oceania"] + value["africa"],
        }
        for region, units in regions.items():
            rows.append(observation(MAKER, month, "production", region, units, edition, name))
        totals.append(published_total(MAKER, month, "production", value["total"], name))

    # Exports from Japan by destination. China is part of Asia.
    sheet = _find_sheet(sheets, "Exports by country")
    north_america, europe = _find_row(sheet, "NorthAmerica"), _find_row(sheet, "Europe")
    others = [
        _find_row(sheet, word)
        for word in ("LatinAmerica", "Asia", "Oceania", "MiddleEast", "Africa", "Others")
    ]
    total_row = _find_row(sheet, "Total")
    for month, column in _month_columns(sheet, edition).items():
        regions = {
            NORTH_AMERICA: to_units(sheet.iat[north_america, column]),
            EUROPE: to_units(sheet.iat[europe, column]),
            REST: sum(to_units(sheet.iat[row, column]) for row in others),
        }
        for region, units in regions.items():
            rows.append(observation(MAKER, month, "exports", region, units, edition, name))
        totals.append(published_total(MAKER, month, "exports", sheet.iat[total_row, column], name))
    return rows, totals
