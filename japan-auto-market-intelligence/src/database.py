"""Build the DuckDB database (star schema) and run the KPI queries.

    python src/database.py            rebuild the database from the clean files
    python src/database.py --kpi      then print every KPI
    python src/database.py --kpi 03   then print one KPI
"""

import argparse
from pathlib import Path

import duckdb
import pandas as pd

from config import DATABASE_FILE, KPI_DIR, POWERTRAIN_FILE, REFERENCE_DIR, SQL_DIR, VOLUMES_FILE

JADA_KPIS = ("04", "05")  # these need the JADA file, which is not in Git


def build(path: Path | str = DATABASE_FILE) -> duckdb.DuckDBPyConnection:
    """Create the database again from the clean files and return a connection."""
    files = [VOLUMES_FILE] + ([POWERTRAIN_FILE] if POWERTRAIN_FILE.exists() else [])
    stg_vehicles = pd.concat([pd.read_csv(file, parse_dates=["month"]) for file in files])
    staging = {"stg_vehicles": stg_vehicles}
    for name in ("makers", "powertrains", "products"):
        staging[f"stg_{name}"] = pd.read_csv(REFERENCE_DIR / f"{name}.csv")

    if path != ":memory:":
        Path(path).unlink(missing_ok=True)
    connection = duckdb.connect(str(path))
    for name, table in staging.items():
        connection.register(name, table)
    for script in ("schema.sql", "load.sql"):
        connection.execute((SQL_DIR / script).read_text(encoding="utf-8"))
    for name in staging:
        connection.unregister(name)
    return connection


def kpi_files(number: str = "") -> list[Path]:
    """SQL files of the KPIs that can be calculated with the data available."""
    files = sorted(KPI_DIR.glob(f"{number}*.sql"))
    return [file for file in files if POWERTRAIN_FILE.exists() or not file.name.startswith(JADA_KPIS)]


def run_kpi(connection: duckdb.DuckDBPyConnection, file: Path) -> pd.DataFrame:
    """Return the result of a query, with sums shown as whole numbers."""
    result = connection.execute(file.read_text(encoding="utf-8"))
    sums = [name for name, kind, *_ in result.description if str(kind) == "HUGEINT"]
    return result.df().astype({name: "Int64" for name in sums})


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--kpi", nargs="?", const="", help="print the KPIs, or only the one with this number")
    options = parser.parse_args()
    with build() as connection:
        count = connection.execute("SELECT count(*) FROM fact_vehicles").fetchone()[0]
        print(f"{DATABASE_FILE.name}: {count:,} rows in fact_vehicles")
        if options.kpi is None:
            return
        for file in kpi_files(options.kpi):
            print(f"\n=== {file.stem}")
            print(run_kpi(connection, file).to_string(index=False))


if __name__ == "__main__":
    main()
