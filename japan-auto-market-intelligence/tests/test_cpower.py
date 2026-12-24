"""The C-Power module: official shares, calculation of the tanks, scenarios."""

import subprocess

import pandas as pd
import pytest

import cpower
import powertrain_mix
from analysis import load_volumes
from config import CPOWER_FILE, FORECASTS_FILE, JAPAN, MIX_FILE, PROJECT_DIR, SCR_FILE


@pytest.fixture(scope="module")
def mix():
    return pd.read_csv(MIX_FILE, parse_dates=["start", "end"])


@pytest.fixture(scope="module")
def demand():
    return pd.read_csv(CPOWER_FILE, parse_dates=["last_known_month", "month"])


@pytest.mark.parametrize("maker, market, column, expected", [
    ("Nissan", JAPAN, "without_tank", 11_586 + 488),  # Leaf + Ariya, April to October 2026
    ("Nissan", "Europe", "without_tank", 13_884 + 5_338 + 2_527),  # Micra + Leaf + Ariya
    ("Nissan", "North America", "plug_in_hybrid", 1_872),  # Rogue PHEV
])
def test_shares_match_the_published_figures(mix, maker, market, column, expected):
    row = mix.query("maker == @maker and market == @market and period == 'recent'")
    if row["end"].item() != pd.Timestamp("2026-10-01"):
        pytest.skip("These figures are those of October 2026.")
    assert row[column].item() == expected


def test_mix_is_complete_and_plausible(mix):
    assert len(mix) == 2 * (5 + 5 + 4)  # Nissan does not publish the rest of the world
    assert mix["sales"].gt(0).all()
    assert (mix["without_tank_pct"] + mix["plug_in_hybrid_pct"]).between(0, 40).all()


@pytest.mark.parametrize("last_month, start", [
    ("2026-10-01", "2026-04-01"),  # fiscal year to date: 7 months
    ("2026-05-01", "2026-01-01"),  # only 2 months of fiscal year: calendar year
    ("2027-02-01", "2026-04-01"),
])
def test_windows_compare_the_same_months(last_month, start):
    periods = powertrain_mix.windows(pd.Timestamp(last_month))
    assert periods["recent"][0] == pd.Timestamp(start)
    assert (periods["recent"].month == periods["year_before"].month).all()
    assert len(periods["recent"]) >= 5


def _share(without_tank, plug_in, gain_without_tank=0.0, gain_plug_in=0.0):
    index = pd.MultiIndex.from_product([["today", "gain"], ["without_tank", "plug_in_hybrid"]])
    return pd.DataFrame([[without_tank, plug_in, gain_without_tank, gain_plug_in]], columns=index)


def test_calculation_by_hand():
    """1,000 cars: 10% electric, 5% plug-in. One year later at half speed: 12% and 6%."""
    assumptions = cpower.load_assumptions()
    cars, share = pd.Series([1000.0]), _share(0.10, 0.05, 0.04, 0.02)
    today = cpower.demand(cars, share, 0, 0.5, assumptions)
    assert [today[cpower.TANK][0], today[cpower.PRESSURISED][0]] == pytest.approx([850, 50])
    later = cpower.demand(cars, share, 12, 0.5, assumptions)
    assert [later[cpower.TANK][0], later[cpower.PRESSURISED][0]] == pytest.approx([820, 60])


def test_shares_never_exceed_all_the_cars():
    result = cpower.demand(pd.Series([1000.0]), _share(0.7, 0.2, 0.5, 0.5), 24, 1.0, cpower.load_assumptions())
    assert all(values.ge(0).all() for values in result.values())


def test_tanks_never_exceed_vehicles(demand):
    forecasts = pd.read_csv(FORECASTS_FILE, parse_dates=["month"])
    vehicles = forecasts[forecasts["indicator"] == "production"].set_index(["maker", "region", "month"])["central"]
    central = demand.query("volume_scenario == 'central' and electrification_scenario == 'stable'")
    tanks = central.groupby(["maker", "region", "month"])["units"].sum()
    assert (tanks <= vehicles.loc[tanks.index] + 1).all()
    assert tanks.sum() / vehicles.sum() > 0.9
    assert set(tanks.index) == set(vehicles.index)


def test_more_electric_cars_mean_fewer_standard_tanks(demand):
    table = demand.pivot_table(index=["product", "volume_scenario"], columns="electrification_scenario",
                               values="units", aggfunc="sum")
    standard, pressurised = table.loc[cpower.TANK], table.loc[cpower.PRESSURISED]
    assert (standard["stable"] > standard["central"]).all() and (standard["central"] > standard["fast"]).all()
    assert (pressurised["stable"] < pressurised["fast"]).all()


def test_estimate_is_close_to_published_sales(mix):
    table = cpower.check_with_sales(load_volumes(), mix, cpower.load_assumptions())
    assert table["gap_pct_of_production"].abs().max() < 0.5


def test_different_tanks_by_powertrain_are_refused():
    assumptions = cpower.load_assumptions()
    assumptions["fuel_tank_per_diesel"] = 2
    with pytest.raises(ValueError):
        cpower.check_assumptions(assumptions)


def test_scr_file_is_ignored_by_git():
    """It is calculated from JADA data, which cannot be republished."""
    path = str(SCR_FILE.relative_to(PROJECT_DIR))
    assert subprocess.run(["git", "check-ignore", "-q", path], cwd=PROJECT_DIR, check=False).returncode == 0


def test_years_until_fall(mix):
    table = cpower.years_until_fall(load_volumes(), mix, cpower.load_assumptions())
    assert (table["fast"] <= table["central"]).all()
    # Plug-in hybrids keep a tank: all tanks together last at least as long as standard ones
    assert (table.loc["all tanks"] >= table.loc["standard tanks"]).all()
