"""Nissan: monthly production, sales in Japan and exports from Japan.

Excel covers January 2025 onwards. Earlier months come from the first page of
the monthly PDF files. Only single months are read: the year-to-date figures
of Nissan start in January for China and in April for the other countries.
"""

import re
from datetime import datetime
from pathlib import Path
from urllib.parse import urljoin

import pandas as pd
import pdfplumber

from config import CHINA, EUROPE, JAPAN, NISSAN_PAGE, NISSAN_PDF_FIRST, NISSAN_PDF_LAST, NISSAN_PDF_URL
from config import NORTH_AMERICA, RAW_DIR, REST
from download import DownloadError, download_once, get_page, source_name
from tidy import edition_month, observation, published_total, to_units

MAKER = "Nissan"
PDF_SECTIONS = {"1.": "sales", "2.": "production", "3.": "exports"}
EXCEL_SECTIONS = {"Retail Sales": "sales", "Global Production": "production", "Vehicle Exports": "exports"}
# Start of the row label -> short name. The first match wins.
LABELS = {
    "sales": {
        "registered vehicles": "registered",
        "mini vehicles": "kei",
        "japan reg": "registered",
        "japan mini": "kei",
        "japan total": "total",
    },
    "production": {
        "japan": "japan",
        "u.s.": "us",
        "us": "us",
        "mexico": "mexico",
        "u.k.": "uk",
        "uk": "uk",
        "spain": "spain",
        "china": "china",
        "others": "others",
        "global": "total",
        "total": "total",
    },
    "exports": {
        "north america": "north america",
        "europe": "europe",
        "middle east": "middle east",
        "others": "others",
        "total": "total",
    },
}


def download() -> list[Path]:
    """Get the latest Excel file and the PDF files of the history."""
    page = get_page(NISSAN_PAGE) or ""
    links = re.findall(r'href="([^"]+/Nissan_Sales_(\d{6})\.xlsx)"', page)
    if not links:
        raise DownloadError(f"No Excel link found on {NISSAN_PAGE}.")
    url, month = max(links, key=lambda link: link[1])
    download_once(urljoin(NISSAN_PAGE, url), f"nissan/nissan_{month}.xlsx", "Nissan Motor")
    for period in pd.period_range(NISSAN_PDF_FIRST, NISSAN_PDF_LAST, freq="M"):
        month = period.strftime("%Y%m")
        url = NISSAN_PDF_URL.format(year=period.year, month=month)
        download_once(url, f"nissan/nissan_{month}.pdf", "Nissan Motor")
    return sorted((RAW_DIR / "nissan").glob("nissan_*.*"))


def _short_name(indicator: str, label: str) -> str | None:
    for start, short in LABELS[indicator].items():
        if label.strip().lower().startswith(start):
            return short
    return None


def _convert(tables: dict, month, edition, name) -> tuple[list[dict], list[dict]]:
    """Turn {indicator: {short name: value}} into clean rows for one month."""
    sales, production, exports = tables["sales"], tables["production"], tables["exports"]
    rows = [
        observation(MAKER, month, "sales", JAPAN, sales[vehicle_class], edition, name, vehicle_class)
        for vehicle_class in ("registered", "kei")
    ]
    regions = {
        "production": {
            JAPAN: production["japan"],
            NORTH_AMERICA: production["us"] + production["mexico"],
            # Only the UK and Spain are shown; France and Russia are in "Others".
            EUROPE: production["uk"] + production.get("spain", 0),
            CHINA: production["china"],
            REST: production["others"],
        },
        "exports": {
            NORTH_AMERICA: exports["north america"],
            EUROPE: exports["europe"],
            REST: exports["middle east"] + exports["others"],
        },
    }
    for indicator, values in regions.items():
        for region, units in values.items():
            rows.append(observation(MAKER, month, indicator, region, units, edition, name))
    totals = [
        published_total(MAKER, month, indicator, table["total"], name) for indicator, table in tables.items()
    ]
    return rows, totals


def _numbers(line: str) -> list[int]:
    """Whole numbers of a PDF line, without the growth rates."""
    words = re.sub(r"\(?\*\d\)?", " ", line).split()
    return [int(word.replace(",", "")) for word in words if re.fullmatch(r"\d[\d,]*", word)]


def parse_pdf_text(text: str, name: str) -> tuple[list[dict], list[dict]]:
    """Read the first page of a monthly PDF: its month and the year before."""
    title = re.search(r"Results\s+for ([A-Z][a-z]+),? (\d{4})", text)
    if not title:
        raise ValueError(f"No month found in the title of {name}.")
    month = pd.Timestamp(datetime.strptime(f"{title.group(1)} {title.group(2)}", "%B %Y"))
    current, previous = {}, {}
    indicator = None
    for line in text.split("\n"):
        if line[:2] in PDF_SECTIONS:
            indicator = PDF_SECTIONS[line[:2]]
            current[indicator], previous[indicator] = {}, {}
        elif line.startswith("*"):  # footnotes
            indicator = None
        elif indicator:
            short, numbers = _short_name(indicator, line), _numbers(line)
            if short and len(numbers) >= 2 and short not in current[indicator]:
                current[indicator][short], previous[indicator][short] = numbers[:2]
    rows, totals = _convert(current, month, month, name)
    old_rows, old_totals = _convert(previous, month - pd.DateOffset(years=1), month, name)
    return rows + old_rows, totals + old_totals


def _parse_excel(path: Path) -> tuple[list[dict], list[dict]]:
    """Read the "Historical" sheet: one block per indicator."""
    sheet = pd.read_excel(path, sheet_name="Historical", header=None, engine="calamine")
    edition = edition_month(path.stem.split("_")[1])
    tables, months, indicator = {}, {}, None
    for row in range(len(sheet)):
        label = next((cell for cell in sheet.iloc[row, :2] if isinstance(cell, str)), "").strip()
        title = next((value for start, value in EXCEL_SECTIONS.items() if label.startswith(start)), None)
        if title:
            indicator = title
        elif label == "Region":
            months = {
                column: pd.Timestamp(cell) for column, cell in enumerate(sheet.iloc[row])
                if isinstance(cell, datetime)
            }
        elif indicator and (short := _short_name(indicator, label)):
            for column, month in months.items():
                if month <= edition:
                    table = tables.setdefault(month, {}).setdefault(indicator, {})
                    table.setdefault(short, to_units(sheet.iat[row, column]))
    rows, totals = [], []
    for month, table in tables.items():
        new_rows, new_totals = _convert(table, month, edition, source_name(path))
        rows += new_rows
        totals += new_totals
    return rows, totals


def parse(path: Path) -> tuple[list[dict], list[dict]]:
    """Read one Nissan file, PDF or Excel."""
    if path.suffix == ".xlsx":
        return _parse_excel(path)
    with pdfplumber.open(path) as pdf:
        return parse_pdf_text(pdf.pages[0].extract_text(), source_name(path))
