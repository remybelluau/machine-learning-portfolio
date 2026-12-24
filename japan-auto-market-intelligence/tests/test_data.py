"""Checks on the clean data itself."""

import subprocess

import pandas as pd
import pytest

from config import EXPORT_REGIONS, MAKERS, POWERTRAIN_FILE, PRODUCTION_REGIONS, PROJECT_DIR, QUALITY_FILE
from config import SOURCE_LOG_FILE, START_MONTH, VOLUMES_FILE
from tidy import KEY

# Yearly totals printed by the publishers, in other tables than the monthly
# figures that we add up.
YEARLY_TOTALS = [
    ("Toyota", "production", 2019, 9_053_517),
    ("Toyota", "production", 2023, 10_033_171),
    ("Toyota", "sales", 2024, 1_441_842),
    ("Toyota", "exports", 2025, 2_031_460),
    ("Honda", "production", 2019, 5_170_595),
    ("Honda", "production", 2024, 3_727_513),
    ("Honda", "sales", 2024, 668_400),
    ("Honda", "exports", 2020, 92_181),
    ("Nissan", "production", 2022, 3_250_800),
    ("Nissan", "production", 2024, 3_144_470),
    ("Nissan", "sales", 2023, 480_578),
    ("Nissan", "exports", 2024, 398_470),
]


@pytest.fixture(scope="module")
def volumes():
    return pd.read_csv(VOLUMES_FILE, parse_dates=["month", "edition"])


@pytest.fixture(scope="module")
def powertrain():
    if not POWERTRAIN_FILE.exists():
        pytest.skip("JADA data is not in Git: run python src/update.py")
    return pd.read_csv(POWERTRAIN_FILE, parse_dates=["month", "edition"])


def test_no_duplicate_and_no_negative(volumes):
    assert not volumes.duplicated(KEY).any()
    assert (volumes["units"] >= 0).all()


def test_scope_is_complete(volumes):
    """Every maker, region and month is there, without any gap."""
    months = pd.date_range(START_MONTH, volumes["month"].max(), freq="MS")
    for indicator, regions in {"production": PRODUCTION_REGIONS, "exports": EXPORT_REGIONS, "sales": ["Japan"]}.items():
        table = volumes[volumes["indicator"] == indicator]
        found = set(table[["maker", "region", "month"]].itertuples(index=False, name=None))
        assert found == {(maker, region, month) for maker in MAKERS for region in regions for month in months}


@pytest.mark.parametrize("maker, indicator, year, expected", YEARLY_TOTALS)
def test_months_add_up_to_the_published_year(volumes, maker, indicator, year, expected):
    rows = volumes.query("maker == @maker and indicator == @indicator and month.dt.year == @year")
    assert rows["units"].sum() == pytest.approx(expected, abs=30)


def test_no_figure_from_the_future(volumes):
    assert (volumes["month"] <= volumes["edition"]).all()


def test_every_figure_has_a_source(volumes):
    assert set(volumes["source_file"]) <= set(pd.read_csv(SOURCE_LOG_FILE)["source_file"])


def test_quality_report_has_no_error():
    assert "error" not in set(pd.read_csv(QUALITY_FILE)["level"])


def test_jada_data_is_ignored_by_git():
    """JADA does not allow its data to be republished."""
    result = subprocess.run(["git", "check-ignore", "-q", str(POWERTRAIN_FILE.relative_to(PROJECT_DIR))],
                            cwd=PROJECT_DIR, check=False)
    assert result.returncode == 0


def test_powertrain(powertrain):
    assert not powertrain.duplicated(KEY).any()
    assert (powertrain["units"] >= 0).all()
    assert set(MAKERS) <= set(powertrain["maker"])
    months = powertrain["month"].drop_duplicates()
    assert len(months) == len(pd.date_range(months.min(), months.max(), freq="MS"))
