"""Quality checks. Each check returns rows of (level, check, where, detail).

Levels: "error" = the data must not be used as is, "warning" = look at it,
"info" = explained or harmless.
"""

import pandas as pd

from config import EXPORT_REGIONS, JAPAN, MAKERS, PRODUCTION_REGIONS, START_MONTH
from tidy import KEY

REPORT_COLUMNS = ["level", "check", "where", "detail"]
ROUNDING = 5  # vehicles: publishers round some figures
BIG_JUMP = 0.5  # change on one year that deserves a look
SMALL_SERIES = 3000  # vehicles a month: below, big changes in % mean little


def _finding(level: str, check: str, where: str, detail: str) -> dict:
    return dict(zip(REPORT_COLUMNS, (level, check, where, detail)))


def check_duplicates(table: pd.DataFrame) -> list[dict]:
    count = int(table.duplicated(KEY).sum())
    return [_finding("error", "duplicates", "all", f"{count} duplicated rows")] if count else []


def check_values(table: pd.DataFrame) -> list[dict]:
    bad = table[table["units"].isna() | (table["units"] < 0)]
    return [
        _finding("error", "negative or missing", f"{row.maker} {row.indicator} {row.region} {row.month:%Y-%m}",
                 str(row.units))
        for row in bad.itertuples()
    ]


def check_months(table: pd.DataFrame, keys: list[str]) -> list[dict]:
    """Each series must have every month between its start and its end."""
    findings = []
    for names, series in table.groupby(keys):
        where = " ".join(map(str, names))
        expected = pd.date_range(series["month"].min(), series["month"].max(), freq="MS")
        missing = expected.difference(series["month"])
        if len(missing):
            findings.append(_finding("error", "missing months", where,
                                     ", ".join(month.strftime("%Y-%m") for month in missing)))
    return findings


def check_scope(table: pd.DataFrame) -> list[dict]:
    """Every maker must have every region, from the first month of the scope."""
    expected = {"production": PRODUCTION_REGIONS, "sales": [JAPAN], "exports": EXPORT_REGIONS}
    findings = []
    for maker in MAKERS:
        for indicator, regions in expected.items():
            for region in regions:
                series = table.query("maker == @maker and indicator == @indicator and region == @region")
                if series.empty or series["month"].min() > pd.Timestamp(START_MONTH):
                    findings.append(_finding(
                        "error", "scope", f"{maker} {indicator} {region}", f"nothing at {START_MONTH}"))
    return findings


def check_totals(rows: pd.DataFrame, totals: pd.DataFrame, by: str = "indicator",
                 used_files: pd.DataFrame | None = None) -> list[dict]:
    """In each file, the detailed rows must add up to the published total.

    A gap in a figure replaced since by a newer edition is only an "info".
    """
    rows = rows[rows["month"] >= START_MONTH].copy()
    if by != "indicator":
        rows["indicator"], rows["maker"] = rows[by], "All"
    keys = ["maker", "month", "indicator", "source_file"]
    summed = rows.groupby(keys)["units"].sum().reset_index()
    both = summed.merge(totals.drop_duplicates(keys), on=keys)
    both["gap"] = both["units"] - both["published_total"]
    used = set() if used_files is None else set(
        used_files[["maker", "month", "indicator", "source_file"]].itertuples(index=False, name=None))
    findings = []
    for row in both[both["gap"].abs() > ROUNDING].itertuples():
        in_use = used_files is None or (row.maker, row.month, row.indicator, row.source_file) in used
        relative = abs(row.gap) / max(row.published_total, 1)
        level = "info" if not in_use else "error" if relative > 0.01 else "warning"
        findings.append(_finding(
            level, "sum differs from published total", f"{row.maker} {row.indicator} {row.month:%Y-%m}",
            f"sum {row.units:,}, published {row.published_total:,}, gap {row.gap:+,} ({row.source_file})"
            + ("" if in_use else " - replaced by a newer edition")))
    return findings


def check_jumps(table: pd.DataFrame, keys: list[str], breaks: pd.DataFrame) -> list[dict]:
    """Group the months where a series changes by more than half in one year."""
    findings = []
    for names, series in table.groupby(keys):
        units = series.groupby("month")["units"].sum().sort_index()
        before = units.shift(12)
        change = units / before - 1
        jump = change[(change.abs() > BIG_JUMP) & (units.combine(before, max) > SMALL_SERIES)].dropna()
        if jump.empty:
            continue
        maker, indicator, region = names
        known = breaks[
            breaks["maker"].isin([maker, "All"]) & breaks["indicator"].isin([indicator, "all"])
            & breaks["region"].isin([region, "all"])
        ]

        def in_known_period(month: pd.Timestamp) -> bool:
            return ((known["start"] <= month) & (month <= known["end"])).any()

        # A rise is also explained when the month of the year before was itself
        # disturbed: this is a rebound.
        explained = [
            month for month in jump.index
            if in_known_period(month) or (jump[month] > 0 and in_known_period(month - pd.DateOffset(years=1)))
        ]
        to_explain = [month for month in jump.index if month not in explained]
        for level, months in (("warning", to_explain), ("info", explained)):
            if months:
                text = ", ".join(f"{month:%Y-%m} ({jump[month]:+.0%})" for month in months)
                findings.append(_finding(
                    level, "big change on one year" + (" (known period)" if level == "info" else ""),
                    " ".join(names), text))
    return findings


def report(findings: list[dict]) -> pd.DataFrame:
    table = pd.DataFrame(findings, columns=REPORT_COLUMNS)
    order = {"error": 0, "warning": 1, "info": 2}
    return table.sort_values("level", key=lambda level: level.map(order), kind="stable", ignore_index=True)
