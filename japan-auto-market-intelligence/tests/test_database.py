"""The database and the KPIs, compared with the same figures calculated in pandas."""

import duckdb
import pandas as pd
import pytest

import database
from config import POWERTRAIN_FILE, SQL_DIR, VOLUMES_FILE

needs_jada = pytest.mark.skipif(not POWERTRAIN_FILE.exists(), reason="JADA data is not in Git")


@pytest.fixture(scope="module")
def connection():
    with database.build(":memory:") as connection:
        yield connection


@pytest.fixture(scope="module")
def volumes():
    return pd.read_csv(VOLUMES_FILE, parse_dates=["month"])


def kpi(connection, number):
    return database.run_kpi(connection, database.kpi_files(number)[0])


def test_no_figure_is_lost(connection, volumes):
    loaded = connection.execute(
        "SELECT maker, indicator, sum(units)::BIGINT FROM vehicles WHERE indicator <> 'registrations' GROUP BY ALL"
    ).fetchall()
    expected = volumes.groupby(["maker", "indicator"])["units"].sum()
    assert {(maker, indicator): units for maker, indicator, units in loaded} == expected.to_dict()


def test_unknown_maker_is_refused(connection):
    """A maker missing from dim_maker must stop the load, not vanish."""
    with duckdb.connect(":memory:") as other:
        other.execute((SQL_DIR / "schema.sql").read_text(encoding="utf-8"))
        for name in ("makers", "powertrains", "products"):
            other.register(f"stg_{name}", pd.read_csv(database.REFERENCE_DIR / f"{name}.csv"))
        bad = pd.read_csv(VOLUMES_FILE, parse_dates=["month"]).head(1).assign(maker="Unknown")
        other.register("stg_vehicles", bad)
        with pytest.raises(duckdb.ConstraintException):
            other.execute((SQL_DIR / "load.sql").read_text(encoding="utf-8"))


@pytest.mark.parametrize("month, fiscal_year", [("2026-03-01", 2025), ("2026-04-01", 2026), ("2025-12-01", 2025)])
def test_japanese_fiscal_year(connection, month, fiscal_year):
    query = "SELECT fiscal_year FROM dim_date WHERE month_start = ?::DATE"
    assert connection.execute(query, [month]).fetchone()[0] == fiscal_year


def test_growth_by_maker_and_region(connection, volumes):
    result = kpi(connection, "01").set_index(["maker", "region"])
    production = volumes[volumes["indicator"] == "production"]
    end = production["month"].max()
    recent = production[production["month"] > end - pd.DateOffset(months=12)]
    before = production[(production["month"] > end - pd.DateOffset(months=24)) & ~production.index.isin(recent.index)]
    assert recent["month"].nunique() == before["month"].nunique() == 12
    for column, table in (("last_12_months", recent), ("previous_12_months", before)):
        expected = table.groupby(["maker", "region"])["units"].sum()
        assert result[column].to_dict() == expected[expected.index.isin(result.index)].to_dict()
        assert result[column].sum() == expected.sum()
    assert result.groupby("maker")["share_of_maker_pct"].sum().tolist() == pytest.approx([100] * 3, abs=0.3)


def test_monthly_trend(connection, volumes):
    result = kpi(connection, "02")
    for maker, table in volumes[volumes["indicator"] == "production"].groupby("maker"):
        units = table.groupby("month")["units"].sum()
        found = result[result["maker"] == maker].set_index("month_start")
        rolling = units.rolling(12).sum()
        assert found["rolling_12_months"].isna().sum() == 11
        assert found["rolling_12_months"].dropna().astype(float).tolist() == rolling.dropna().tolist()
        growth = (100 * units / units.shift(12) - 100).dropna()
        assert found["growth_on_one_year_pct"].dropna().tolist() == pytest.approx(growth.tolist(), abs=0.051)


def test_export_weight(connection, volumes):
    result = kpi(connection, "03").set_index(["maker", "fiscal_label"])
    year = volumes[volumes["month"].between("2024-04-01", "2025-03-01") & (volumes["maker"] == "Toyota")]
    built = year.query("indicator == 'production' and region == 'Japan'")["units"].sum()
    exported = year.query("indicator == 'exports'")["units"].sum()
    assert result.loc[("Toyota", "FY2024"), "export_share_pct"] == pytest.approx(100 * exported / built, abs=0.051)
    assert "FY2018" not in result.index.get_level_values("fiscal_label")


@needs_jada
def test_market_share(connection):
    result = kpi(connection, "04").set_index("maker")
    table = pd.read_csv(POWERTRAIN_FILE, parse_dates=["month"])
    last = table["month"].max()
    same_months = table[table["month"].dt.month <= last.month]
    units = same_months.groupby([same_months["month"].dt.year, "maker"])["units"].sum().unstack()
    share = 100 * units.div(units.sum(axis=1), axis=0)
    for maker in ("Toyota", "Honda", "Nissan", "Imported"):
        assert result.loc[maker, "share_pct"] == pytest.approx(share.loc[last.year, maker], abs=0.051)
        change = share.loc[last.year, maker] - share.loc[last.year - 1, maker]
        assert result.loc[maker, "change_in_points"] == pytest.approx(change, abs=0.051)


@needs_jada
def test_powertrain_mix(connection):
    result = kpi(connection, "05")
    shares = [column for column in result if column.endswith("_pct") and column != "with_fuel_tank_pct"]
    assert (result[shares].sum(axis=1) - 100).abs().max() < 0.3
    no_tank = result["battery_electric_pct"] + result["hydrogen_pct"]
    assert (result["with_fuel_tank_pct"] + no_tank - 100).abs().max() < 0.2
