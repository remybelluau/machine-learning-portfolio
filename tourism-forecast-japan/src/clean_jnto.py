"""Turn the JNTO Excel file into one tidy table: one row per month and country.

Usage: python src/clean_jnto.py

Output columns:
    date         first day of the month
    level        "total", "region" or "country"
    name         English name
    region       continent (empty for the total)
    arrivals     number of visitors
    is_estimate  True when JNTO marks the figure as an estimate (italics)
"""

import re

import openpyxl
import pandas as pd

from config import (
    COUNTRIES,
    JNTO_CLEAN_FILE,
    JNTO_RAW_FILE,
    REGION_TOTALS,
    SKIPPED_SUBTOTALS,
    TOTAL_LABEL,
)


def find_month_columns(sheet) -> tuple[int, dict[int, int]]:
    """Return the header row number and a {month: column number} mapping."""
    for row in sheet.iter_rows():
        months = {}
        for cell in row:
            match = re.fullmatch(r"(\d{1,2})月", str(cell.value or "").strip())
            if match:
                months[int(match.group(1))] = cell.column
        if len(months) == 12:
            return row[0].row, months
    raise ValueError(f"No row with the 12 months in sheet {sheet.title}")


def describe_label(label: str) -> tuple[str, str, str] | None:
    """Return (level, English name, region), or None if the row is skipped."""
    if label == TOTAL_LABEL:
        return "total", "All countries", ""
    if label in REGION_TOTALS:
        return "region", REGION_TOTALS[label], REGION_TOTALS[label]
    if label in COUNTRIES:
        name, region = COUNTRIES[label]
        return "country", name, region
    if label in SKIPPED_SUBTOTALS:
        return None
    raise ValueError(f"Unknown label {label!r}: add it to config.py")


def read_sheet(sheet) -> list[dict]:
    """Read one yearly sheet into a list of records."""
    year = int(sheet.title)
    header_row, months = find_month_columns(sheet)
    records = []
    for row in sheet.iter_rows(min_row=header_row + 1):
        # The label is in the first or second column, depending on the year.
        label = next((str(c.value).strip() for c in row[: months[1] - 1] if c.value), None)
        values = {month: row[column - 1] for month, column in months.items()}
        if label is None or not any(isinstance(c.value, (int, float)) for c in values.values()):
            continue  # empty row or footnote
        described = describe_label(label)
        if described is None:
            continue
        level, name, region = described
        for month, cell in values.items():
            if cell.value is None:
                continue  # month not published yet
            if not isinstance(cell.value, (int, float)):
                raise ValueError(f"Unexpected value {cell.value!r} in {year}-{month}, {name}")
            records.append(
                {
                    "date": pd.Timestamp(year, month, 1),
                    "level": level,
                    "name": name,
                    "region": region,
                    "arrivals": int(cell.value),
                    "is_estimate": bool(cell.font.italic),
                }
            )
    return records


def check_arrivals(df: pd.DataFrame) -> None:
    """Stop if the table is inconsistent, instead of hiding the problem."""
    if df.duplicated(["date", "level", "name"]).any():
        raise ValueError("Duplicated month and country")
    if (df["arrivals"] < 0).any():
        raise ValueError("Negative arrivals")

    for (level, name), dates in df.groupby(["level", "name"])["date"]:
        expected = pd.date_range(dates.min(), dates.max(), freq="MS")
        if len(dates) != len(expected):
            raise ValueError(f"Missing months for {level} {name}")

    # Regions must add up to the published total, where all are published.
    regions = df[df["level"] == "region"].pivot(index="date", columns="name", values="arrivals").dropna()
    total = df[df["level"] == "total"].set_index("date")["arrivals"]
    gap = regions.sum(axis=1) - total.reindex(regions.index)
    if (gap != 0).any():
        raise ValueError(f"Regions do not add up to the total:\n{gap[gap != 0]}")


def clean_jnto() -> pd.DataFrame:
    """Read every yearly sheet, check the result and save it as CSV."""
    workbook = openpyxl.load_workbook(JNTO_RAW_FILE, data_only=True)
    records = [record for sheet in workbook.worksheets for record in read_sheet(sheet)]
    df = pd.DataFrame(records).sort_values(["date", "level", "name"], ignore_index=True)
    check_arrivals(df)
    JNTO_CLEAN_FILE.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(JNTO_CLEAN_FILE, index=False, encoding="utf-8")
    print(
        f"{len(df):,} rows, {df['date'].min():%Y-%m} to {df['date'].max():%Y-%m}, "
        f"{df.loc[df['level'] == 'country', 'name'].nunique()} countries -> {JNTO_CLEAN_FILE}"
    )
    return df


if __name__ == "__main__":
    clean_jnto()
