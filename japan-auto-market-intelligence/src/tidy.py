"""The common format of every source: one row = one figure."""

import re

import pandas as pd

KEY = ["maker", "month", "indicator", "region", "vehicle_class", "powertrain"]

MONTH_NUMBERS = {
    name: number
    for number, name in enumerate(
        ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"], start=1
    )
}
MONTH_LABEL = re.compile(r"^([A-Z][a-z]{2})[a-z]*\.?\s*(\d{4})$")
EMPTY_CELLS = {"", "-", "―", "－"}


def parse_month(label) -> pd.Timestamp | None:
    """Read labels such as 'Jan.2024' or 'July.2024'."""
    match = MONTH_LABEL.match(str(label).strip())
    if not match or match.group(1) not in MONTH_NUMBERS:
        return None
    return pd.Timestamp(int(match.group(2)), MONTH_NUMBERS[match.group(1)], 1)


def edition_month(yyyymm: str) -> pd.Timestamp:
    """'202610' -> 1 October 2026."""
    return pd.Timestamp(int(yyyymm[:4]), int(yyyymm[4:6]), 1)


def to_units(value) -> int:
    """Convert a cell to a number of vehicles. A dash or an empty cell is 0."""
    if isinstance(value, str) and value.strip() in EMPTY_CELLS:
        return 0
    if pd.isna(value):
        return 0
    return round(float(value))


def observation(maker, month, indicator, region, units, edition, source_file,
                vehicle_class="all", powertrain="all") -> dict:
    """Build one row of the clean data."""
    return {
        "maker": maker,
        "month": month,
        "indicator": indicator,
        "region": region,
        "vehicle_class": vehicle_class,
        "powertrain": powertrain,
        "units": to_units(units),
        "edition": edition,
        "source_file": source_file,
    }


def published_total(maker, month, indicator, total, source_file) -> dict:
    """Total printed by the publisher, used for checks only."""
    return {
        "maker": maker,
        "month": month,
        "indicator": indicator,
        "published_total": to_units(total),
        "source_file": source_file,
    }
