"""Quality checks on the half-hourly TEPCO table.

"error" = do not use the data as is. "warning" = look at it.
December 2025 to November 2026 is kept for the final test: only its format is checked, and
the report gives counts, never values.
"""
import pandas as pd

FINAL_TEST = (pd.Timestamp("2025-12-01"), pd.Timestamp("2026-12-01"))  # end excluded
LOWEST, HIGHEST = 10_000, 70_000  # MW. Wide limits, chosen by hand: outside means a mistake in the file
BIG_JUMP = 5_000   # MW between two half-hours
TOTAL_GAP = 50     # MW between demand and the sum of supply. TEPCO announces rounding gaps


def finding(level: str, check: str, rows, detail: str = "") -> dict:
    return {"level": level, "check": check, "count": len(rows),
            "first": f"{rows[0]:%Y-%m-%d %H:%M}" if len(rows) else "", "detail": detail}


def check_format(table: pd.DataFrame, begin: pd.Timestamp, end: pd.Timestamp) -> list[dict]:
    """Every half-hour is there once, from `begin` to `end` (excluded), with possible values."""
    index = table.index
    expected = pd.date_range(begin, end, freq="30min", inclusive="left")
    results = [
        finding("error", "duplicated half-hours", index[index.duplicated()]),
        finding("error", "missing half-hours", expected.difference(index)),
        finding("error", "times that are not a half-hour", index[(index.minute % 30 != 0)]),
    ]
    for column in table.columns:
        results.append(finding("error", f"empty values: {column}", index[table[column].isna()]))
    demand = table["demand"]
    results.append(finding("error", "impossible demand", index[(demand < LOWEST) | (demand > HIGHEST)],
                           f"outside {LOWEST:,} to {HIGHEST:,} MW"))
    for column in ("solar", "solar_curtailed"):
        results.append(finding("error", f"negative {column}", index[table[column] < 0]))
    return results


def check_values(table: pd.DataFrame) -> list[dict]:
    """Strange but possible values. Development period only."""
    index = table.index
    jump = table["demand"].diff().abs()
    night = (index.hour >= 20) | (index.hour < 4)
    gap = (table["demand"] - table["supply_total"]).abs()
    return [
        finding("warning", "big jump of demand", index[jump > BIG_JUMP], f"more than {BIG_JUMP:,} MW in 30 minutes"),
        finding("warning", "solar at night", index[night & (table["solar"] > 0)], "between 20:00 and 4:00"),
        finding("warning", "demand differs from total supply", index[gap > TOTAL_GAP],
                f"by more than {TOTAL_GAP} MW"),
    ]


def report(table: pd.DataFrame, end: pd.Timestamp) -> pd.DataFrame:
    table = table[table.index < end]
    start, stop = FINAL_TEST
    kept_apart = table[(table.index >= start) & (table.index < stop)]
    development = table[table.index < start]
    parts = [("development", check_format(development, table.index.min().normalize(), min(end, start)) + check_values(development))]
    if len(kept_apart):
        parts.append(("final test", check_format(kept_apart, start, min(end, stop))))
    later = table[table.index >= stop]
    if len(later):
        parts.append(("after the final test", check_format(later, stop, end)))
    return pd.DataFrame([{"period": name, **row} for name, rows in parts for row in rows])
