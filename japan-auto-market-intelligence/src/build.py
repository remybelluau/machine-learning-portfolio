"""Combine the sources into one clean table and track revised figures."""

from pathlib import Path

import pandas as pd

from config import START_MONTH
from tidy import KEY

COLUMNS = KEY + ["units", "edition", "source_file"]
DATES = ["month", "edition"]
REVISION_COLUMNS = KEY + [
    "old_units", "new_units", "difference", "old_edition", "new_edition", "old_source_file", "new_source_file",
]


def load(path: Path) -> pd.DataFrame:
    """Read a clean file. A missing file gives an empty table."""
    if not path.exists():
        return pd.DataFrame(columns=COLUMNS)
    return pd.read_csv(path, parse_dates=DATES)[COLUMNS]


def combine(rows: list[dict], previous: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (latest figures, revisions).

    The same month is often published several times. The latest edition wins,
    and every change between two editions is written down. `previous` is the
    table of the last run: it keeps months that a website no longer offers.
    """
    new = pd.DataFrame(rows, columns=COLUMNS)
    # `previous` comes first: with the same edition, the figure just read wins.
    table = pd.concat([previous, new], ignore_index=True) if len(previous) else new
    table = table[table["month"] >= START_MONTH]
    table = table.drop_duplicates(KEY + ["edition"], keep="last")
    table = table.sort_values(KEY + ["edition"], ignore_index=True)

    older = table.groupby(KEY)[["units", "edition", "source_file"]].shift(1).add_prefix("old_")
    both = table.rename(columns={"units": "new_units", "edition": "new_edition", "source_file": "new_source_file"})
    both = both.join(older)
    revisions = both[both["old_units"].notna() & (both["old_units"] != both["new_units"])].copy()
    revisions["old_units"] = revisions["old_units"].astype(int)
    revisions["difference"] = revisions["new_units"] - revisions["old_units"]

    latest = table.drop_duplicates(KEY, keep="last").reset_index(drop=True)
    latest["units"] = latest["units"].astype(int)
    return latest, revisions[REVISION_COLUMNS].reset_index(drop=True)


def merge_revisions(new: pd.DataFrame, path: Path) -> pd.DataFrame:
    """Add the new revisions to those already written down."""
    if path.exists():
        old = pd.read_csv(path, parse_dates=["month", "old_edition", "new_edition"])
        new = pd.concat([old, new], ignore_index=True) if len(new) else old
    return new.drop_duplicates(KEY + ["old_edition", "new_edition"], keep="last").sort_values(
        KEY + ["new_edition"], ignore_index=True)


def save(table: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(path, index=False, date_format="%Y-%m-%d")
