"""Monthly update: new JNTO figures, new forecast, and a summary to read before publishing.

Usage: python src/update_month.py [summary file]

1. download the JNTO file and stop if there is no new month
2. check the new figures (an impossible value stops the update, an unusual one is reported)
3. compare the previous forecasts with the new figures
4. compute the next 12 months

The surveys (nights, spending, Tokyo) are not updated here: they change rarely and
their files have no fixed address.
"""

import os
import subprocess
import sys
from pathlib import Path

import pandas as pd

import data
from clean_jnto import clean_jnto
from config import FORECAST_FILE, FORECAST_GROUPS, JNTO_CLEAN_FILE
from download_jnto import download_jnto
from forecast_log import check_log, load_log

GROUPS = list(FORECAST_GROUPS)
MEMBERS = [country for names in FORECAST_GROUPS.values() for country in names]
UNUSUAL_GROWTH = 40  # % against the same month last year
UNUSUAL_REVISION = 5  # % against the figure published before
UNUSUAL_FORECAST = 10  # % on the total of the 11 months also covered by the previous forecast


def load_months() -> pd.DataFrame:
    """Arrivals of the countries to forecast, without the months that are not published."""
    return data.load_arrivals()[MEMBERS].dropna(how="all")


def check_new_months(before: pd.DataFrame, after: pd.DataFrame) -> list[str]:
    """Stop on impossible figures, return a warning for each unusual one."""
    if not before.index.isin(after.index).all():
        raise ValueError("Months published before are missing from the new file")
    new = after.loc[after.index > before.index.max()]
    if new.isna().any().any():
        raise ValueError(f"A country is missing in the new months:\n{new}")
    if (new <= 0).any().any():
        raise ValueError(f"Zero or negative arrivals:\n{new}")

    warnings = []
    growth = 100 * (after / after.shift(12) - 1)
    for date, row in growth.loc[new.index].iterrows():
        for country, value in row[row.abs() > UNUSUAL_GROWTH].items():
            warnings.append(f"{country}, {date:%B %Y}: {value:+.0f}% compared with one year before")
    revision = 100 * (after.loc[before.index] / before - 1)
    for date, row in revision.iterrows():
        for country, value in row[row.abs() > UNUSUAL_REVISION].items():
            warnings.append(f"{country}, {date:%B %Y}: figure revised by {value:+.1f}% by JNTO")
    return warnings


def check_new_forecast(old: pd.DataFrame, new: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    """Compare the new forecast with the previous one, on the months covered by both."""
    both = old.merge(new, on=["series", "date"], suffixes=("_old", "_new"))
    total = both.groupby("series")[["forecast_old", "forecast_new"]].sum().loc[GROUPS]
    total["change"] = 100 * (total["forecast_new"] / total["forecast_old"] - 1)
    unusual = total.loc[total["change"].abs() > UNUSUAL_FORECAST, "change"]
    return total, [f"{name}: the forecast moved by {value:+.0f}%" for name, value in unusual.items()]


def write_table(header: list[str], rows: list[list[str]]) -> str:
    """Markdown table."""
    lines = [header, ["---"] * len(header), *rows]
    return "\n".join(f"| {' | '.join(line)} |" for line in lines)


def write_summary(checked: pd.DataFrame, total: pd.DataFrame, warnings: list[str], last: pd.Timestamp) -> str:
    """Text of the pull request: what is new, was the forecast right, what to look at."""
    months = checked[checked["series"].isin(GROUPS)]
    latest = months.sort_values("origin").drop_duplicates(["series", "date"], keep="last").sort_values(["date", "series"])
    reality = write_table(
        ["Month", "Visitors", "Forecast", "Likely range (80%)", "Reality", "Error", "Error when copying last year"],
        [
            [
                f"{row.date:%B %Y}", row.series, f"{row.forecast:,.0f}", f"{row.low:,.0f} to {row.high:,.0f}",
                f"{row.actual:,.0f}", f"{row.forecast_error:+.1f}%", f"{row.naive_error:+.1f}%",
            ]
            for row in latest.itertuples()
        ],
    )
    change = write_table(
        ["Visitors", "Previous forecast", "New forecast", "Change"],
        [[name, f"{row.forecast_old:,.0f}", f"{row.forecast_new:,.0f}", f"{row.change:+.1f}%"] for name, row in total.iterrows()],
    )
    inside = f"{latest['inside'].sum()} of {len(latest)}"
    points = "\n".join(f"- {warning}" for warning in warnings) or "Nothing unusual was found."
    return f"""JNTO has published the arrivals of **{last:%B %Y}**. Nothing is online until this pull request is merged.

## To check before merging

{points}

## Was the previous forecast right?

{reality if len(latest) else "No published forecast covers the new months."}

Figures inside the likely range: {inside}.

## New forecast, on the months covered by both

{change}

To accept: **Merge pull request**. To refuse: **Close pull request**, the app keeps its current version.
"""


def run(script: str) -> None:
    """Run another script of this folder, and stop if it fails."""
    subprocess.run([sys.executable, str(Path(__file__).with_name(script))], check=True)


def tell_github(**values: str) -> None:
    """Pass values to the next steps of the GitHub workflow."""
    if "GITHUB_OUTPUT" in os.environ:
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as file:
            file.writelines(f"{name}={value}\n" for name, value in values.items())


def update_month(summary_file: Path) -> bool:
    """Run the whole update. Returns False when JNTO has published nothing new."""
    published = JNTO_CLEAN_FILE.read_bytes()
    before = load_months()
    old_forecast = pd.read_csv(FORECAST_FILE, parse_dates=["date"])
    log = load_log()

    download_jnto()
    clean_jnto()
    after = load_months()
    last = after.index.max()
    if last <= before.index.max():
        JNTO_CLEAN_FILE.write_bytes(published)  # small revisions wait for the next month
        print(f"Nothing new: JNTO still stops at {last:%B %Y}")
        tell_github(new_month="")
        return False

    warnings = check_new_months(before, after)
    for script in ("collect_holidays.py", "make_forecast.py", "make_regional_forecast.py"):
        run(script)

    new_forecast = pd.read_csv(FORECAST_FILE, parse_dates=["date"])
    total, moved = check_new_forecast(old_forecast, new_forecast)
    groups = data.sum_groups(after, FORECAST_GROUPS)
    checked = check_log(log, groups.loc[groups.index > before.index.max()])
    summary_file.write_text(write_summary(checked, total, warnings + moved, last), encoding="utf-8")
    print(f"Summary -> {summary_file}")
    tell_github(new_month=f"{last:%Y-%m}")
    return True


if __name__ == "__main__":
    update_month(Path(sys.argv[1] if len(sys.argv) > 1 else "update_summary.md"))
