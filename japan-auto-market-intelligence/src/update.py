"""Monthly update: download, clean, check, load the database. One command does everything.

    python src/update.py             download the new files and rebuild the data
    python src/update.py --offline   use the files already in data/raw
    python src/update.py --rebuild   ignore the clean data of the last run
"""

import argparse
import sys

import pandas as pd
import requests

import collect_honda
import collect_jada
import collect_nissan
import collect_toyota
import database
import quality
from build import combine, load, merge_revisions, save
from config import BREAKS_FILE, DATABASE_FILE, POWERTRAIN_FILE, POWERTRAIN_QUALITY_FILE
from config import POWERTRAIN_REVISIONS_FILE, QUALITY_FILE, RAW_DIR, REVISIONS_FILE, VOLUMES_FILE
from download import DownloadError

VOLUME_SOURCES = {"toyota": collect_toyota, "honda": collect_honda, "nissan": collect_nissan}
SERIES = ["maker", "indicator", "region"]


def collect(name: str, module, offline: bool) -> tuple[list[dict], list[dict]]:
    """Download the files of one source, then read all of them."""
    print(f"{name}:")
    files = sorted(path for path in (RAW_DIR / name).glob("*.*"))
    if not offline:
        try:
            files = module.download()
        except (DownloadError, requests.RequestException) as error:
            # One website out of order must not block the others.
            print(f"  WARNING, not updated: {error}")
    rows, totals = [], []
    for path in files:
        try:
            new_rows, new_totals = module.parse(path)
        except (ValueError, KeyError, StopIteration) as error:
            raise SystemExit(f"{path.name} cannot be read, its layout may have changed: {error!r}") from error
        rows += new_rows
        totals += new_totals
    print(f"  {len(files)} files, {len(rows):,} figures read")
    return rows, totals


def update(rows: list[dict], path, revisions_path, rebuild: bool) -> pd.DataFrame:
    """Save the latest figures and the revisions of one table."""
    previous = load(path).iloc[0:0] if rebuild else load(path)
    table, revisions = combine(rows, previous)
    if table.empty:
        raise SystemExit(f"No data for {path.name}: run without --offline first.")
    save(table, path)
    save(merge_revisions(revisions, revisions_path), revisions_path)
    return table


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--offline", action="store_true", help="do not download anything")
    parser.add_argument("--rebuild", action="store_true", help="ignore the clean data of the last run")
    options = parser.parse_args()

    rows, totals = [], []
    for name, module in VOLUME_SOURCES.items():
        new_rows, new_totals = collect(name, module, options.offline)
        rows += new_rows
        totals += new_totals
    volumes = update(rows, VOLUMES_FILE, REVISIONS_FILE, options.rebuild)

    fuel_rows, fuel_totals = collect("jada", collect_jada, options.offline)
    powertrain = update(fuel_rows, POWERTRAIN_FILE, POWERTRAIN_REVISIONS_FILE, options.rebuild)

    breaks = pd.read_csv(BREAKS_FILE, parse_dates=["start", "end"])
    findings = quality.check_scope(volumes) + quality.check_jumps(volumes, SERIES, breaks)
    findings += quality.check_totals(pd.DataFrame(rows), pd.DataFrame(totals), used_files=volumes)
    findings += quality.check_months(volumes, SERIES + ["vehicle_class"])
    findings += quality.check_duplicates(volumes) + quality.check_values(volumes)
    save(quality.report(findings), QUALITY_FILE)

    # These checks can quote JADA figures: their report stays out of Git too.
    in_scope = powertrain[powertrain["maker"].isin(volumes["maker"])]
    fuel_findings = quality.check_totals(pd.DataFrame(fuel_rows), pd.DataFrame(fuel_totals), by="powertrain")
    fuel_findings += quality.check_months(in_scope, ["maker", "powertrain"])
    fuel_findings += quality.check_duplicates(powertrain) + quality.check_values(powertrain)
    save(quality.report(fuel_findings), POWERTRAIN_QUALITY_FILE)
    report = quality.report(findings + fuel_findings)

    print(f"\n{VOLUMES_FILE.name}: {len(volumes):,} rows, "
          f"{volumes['month'].min():%Y-%m} to {volumes['month'].max():%Y-%m}")
    print(f"{POWERTRAIN_FILE.name}: {len(powertrain):,} rows, "
          f"{powertrain['month'].min():%Y-%m} to {powertrain['month'].max():%Y-%m} (not in Git)")
    counts = report["level"].value_counts()
    print("Quality: " + ", ".join(f"{counts.get(level, 0)} {level}" for level in ("error", "warning", "info")))
    for row in report[report["level"] != "info"].itertuples():
        print(f"  [{row.level}] {row.where}: {row.check}. {row.detail}")
    if counts.get("error", 0):
        sys.exit("The data contains errors, the database was not rebuilt: see data/processed/quality_report.csv")
    database.build().close()
    print(f"Database rebuilt: {DATABASE_FILE.name}")


if __name__ == "__main__":
    main()
