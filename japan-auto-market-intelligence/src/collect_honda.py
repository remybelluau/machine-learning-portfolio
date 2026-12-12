"""Honda: monthly production, sales in Japan and exports from Japan.

The file has two parts: the last two years in detail, and the years since 2013
in a simpler table ("CY2013-2024").
"""

import re
from pathlib import Path
from urllib.parse import urljoin

import pandas as pd

from config import CHINA, EUROPE, HONDA_PAGE, JAPAN, NORTH_AMERICA, RAW_DIR, REST
from download import DownloadError, download_once, get_page, source_name
from tidy import MONTH_NUMBERS, edition_month, observation, published_total, to_units

MAKER = "Honda"
HISTORY_BLOCKS = {
    "Automobile Production Data": "production",
    "Japan Domestic Market Sales": "sales",
    "Export from Japan": "exports",
}


def download() -> list[Path]:
    """Get the latest Honda file."""
    page = get_page(HONDA_PAGE) or ""
    links = re.findall(r'href="([^"]+_(\d{6})_detailed_data[^"]*\.xlsx)"', page)
    if not links:
        raise DownloadError(f"No Excel link found on {HONDA_PAGE}.")
    url, month = max(links, key=lambda link: link[1])
    download_once(urljoin(HONDA_PAGE, url), f"honda/honda_{month}.xlsx", "Honda Motor")
    return sorted((RAW_DIR / "honda").glob("honda_*.xlsx"))


def _text(value) -> str:
    return re.sub(r"\s", "", value) if isinstance(value, str) else ""


def _pick(values: dict, word: str) -> int:
    """Value of the first label containing `word`."""
    for label, value in values.items():
        if word in label:
            return value
    raise ValueError(f"No row found for {word}: the layout of the Honda file has changed.")


def _production(japan, north_america, europe, china, rest) -> dict:
    return {JAPAN: japan, NORTH_AMERICA: north_america, EUROPE: europe, CHINA: china, REST: rest}


def _exports(north_america, europe, rest) -> dict:
    return {NORTH_AMERICA: north_america, EUROPE: europe, REST: rest}


class _Output:
    """Collect the clean rows and the published totals of one file."""

    def __init__(self, edition: pd.Timestamp, name: str):
        self.edition, self.name = edition, name
        self.rows, self.totals = [], []

    def add_regions(self, month, indicator, regions: dict, total: int) -> None:
        for region, units in regions.items():
            self.rows.append(observation(MAKER, month, indicator, region, units, self.edition, self.name))
        self.totals.append(published_total(MAKER, month, indicator, total, self.name))

    def add_sales(self, month, registered: int, kei: int, total: int) -> None:
        for vehicle_class, units in (("registered", registered), ("kei", kei)):
            self.rows.append(observation(
                MAKER, month, "sales", JAPAN, units, self.edition, self.name, vehicle_class))
        self.totals.append(published_total(MAKER, month, "sales", total, self.name))


def _recent_months(sheet: pd.DataFrame, edition: pd.Timestamp):
    """Yield (month, {row label: value}) from a detailed sheet.

    Each sheet holds one table per year, then a table of growth rates (YonY)
    that is skipped.
    """
    headers = [
        row for row in range(len(sheet))
        if any(_text(cell).endswith("/Jan.") for cell in sheet.iloc[row])
    ]
    for position, header in enumerate(headers):
        columns = {}
        for column, cell in enumerate(sheet.iloc[header]):
            match = re.search(r"/([A-Z][a-z]{2})", _text(cell))
            if match and match.group(1) in MONTH_NUMBERS:
                columns[MONTH_NUMBERS[match.group(1)]] = column
        year = str(sheet.iat[header - 2, columns[1]]).split(".")[0]
        if not year.isdigit():
            continue
        end = headers[position + 1] - 3 if position + 1 < len(headers) else len(sheet)
        labels = {}
        for row in range(header + 1, end):
            label = next((_text(cell) for cell in sheet.iloc[row, :4] if _text(cell)), "")
            # Regions come in column 1 and their countries further right.
            if label and (_text(sheet.iat[row, 1]) or label not in labels):
                labels.setdefault(label, row)
        for number, column in columns.items():
            month = pd.Timestamp(int(year), number, 1)
            if month <= edition:
                yield month, {label: to_units(sheet.iat[row, column]) for label, row in labels.items()}


def _parse_recent(sheets: dict, output: _Output) -> None:
    for month, value in _recent_months(sheets["生産_Production"], output.edition):
        regions = _production(
            japan=_pick(value, "日本/Japan"),
            north_america=_pick(value, "北米/NorthAmerica"),
            europe=0,  # not in the table: Honda has had no plant in Europe since 2022
            china=_pick(value, "中国/China"),
            rest=_pick(value, "南米/") + _pick(value, "アジア＆") + _pick(value, "その他/Other"),
        )
        output.add_regions(month, "production", regions, _pick(value, "WorldProductionTotal"))
    for month, value in _recent_months(sheets["販売_Sales"], output.edition):
        output.add_sales(month, _pick(value, "登録車/"), _pick(value, "届出車/"), _pick(value, "日本/Japan"))
    for month, value in _recent_months(sheets["輸出_Exports"], output.edition):
        regions = _exports(
            _pick(value, "北米/"), _pick(value, "欧州/"), _pick(value, "アジア/") + _pick(value, "その他/"))
        output.add_regions(month, "exports", regions, _pick(value, "輸出合計"))


def _parse_history(sheet: pd.DataFrame, output: _Output) -> None:
    indicator, year, table = None, None, {}

    def flush() -> None:
        """Convert the table of one year."""
        for number in range(1, 13) if table else []:
            month = pd.Timestamp(year, number, 1)
            value = {label: to_units(cells[number]) for label, cells in table.items()}
            if indicator == "sales":
                output.add_sales(
                    month, value["Registrations"], value["Mini-Vehicles"], value["HondaBrandTotal"])
            elif indicator == "production":
                regions = _production(
                    japan=value["Japan*1"],
                    north_america=value["NorthAmerica*2"],
                    europe=value.get("Europe", 0),  # the row disappears in 2022
                    china=value["(China)"],
                    rest=value["Asia"] - value["(China)"] + value["Others"],
                )
                output.add_regions(month, indicator, regions, value["WorldwideTotal"])
            else:
                regions = _exports(value["NorthAmerica"], value["Europe"], value["Asia"] + value["Others"])
                output.add_regions(month, indicator, regions, value["Total"])

    for row in range(len(sheet)):
        first = sheet.iat[row, 0]
        text = str(first).strip()
        if text in HISTORY_BLOCKS:
            flush()
            indicator, table = HISTORY_BLOCKS[text], {}
        elif re.fullmatch(r"20\d\d(\.0)?", text):
            flush()
            year, table = int(float(text)), {}
        elif indicator and year and isinstance(first, str) and pd.notna(sheet.iat[row, 1]):
            table[_text(first)] = sheet.iloc[row].tolist()
    flush()


def parse(path: Path) -> tuple[list[dict], list[dict]]:
    """Read one Honda file."""
    sheets = pd.read_excel(path, sheet_name=None, header=None, engine="calamine")
    output = _Output(edition_month(path.stem.split("_")[1]), source_name(path))
    _parse_recent(sheets, output)
    _parse_history(next(s for title, s in sheets.items() if re.fullmatch(r"CY2013-\d{4}", title)), output)
    return output.rows, output.totals
