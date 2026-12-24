"""The H2-Power module: history, Bass model, scenarios."""

import numpy as np
import pandas as pd
import pytest

import h2power
from config import H2POWER_FILE, RAW_DIR


@pytest.fixture(scope="module")
def history():
    if not any((RAW_DIR / "toyota").glob("toyota_*.xlsx")):
        pytest.skip("The carmakers' files are not in Git: run python src/update.py")
    return h2power.load_history()


@pytest.fixture(scope="module")
def assumptions():
    return h2power.load_assumptions()


@pytest.fixture(scope="module")
def bass(history):
    return h2power.fit_bass(h2power.hybrid_sales(history))


@pytest.mark.parametrize("powertrain, year, units", [
    ("HEV", 2008, 104_400), ("HEV", 2012, 667_043), ("FCEV", 2021, 2_447), ("FCEV", 2025, 422)])
def test_history_matches_the_published_figures(history, powertrain, year, units):
    found = history.query("powertrain == @powertrain and market == 'Japan' and year == @year")
    assert found["units"].item() == units


def test_history_has_no_missing_year(history):
    for _, table in history.groupby(["powertrain", "market"]):
        assert table["year"].diff().dropna().eq(1).all()


def test_fit_finds_a_known_curve():
    """Sales made with known parameters must give these parameters back."""
    sales = pd.Series(h2power.yearly_sales(np.arange(1, 21), 0.005, 0.4, 2e6))
    found = h2power.fit_bass(sales)
    assert [found["p"], found["q"], found["market"]] == pytest.approx([0.005, 0.4, 2e6], rel=0.02)


def test_bass_curve_goes_from_zero_to_the_whole_market():
    curve = h2power.adopted(np.arange(0, 100), 0.005, 0.4)
    assert curve[0] == 0 and curve[-1] == pytest.approx(1)
    assert (np.diff(curve) >= 0).all()


def test_trucks_pass_through_the_chosen_points(assumptions, bass):
    fleet = {name: h2power.truck_fleet(assumptions, bass, name) for name in h2power.SCENARIOS}
    assert all(line[2025] == pytest.approx(160) for line in fleet.values())
    assert fleet["high"][2030] == pytest.approx(17_000)
    assert fleet["central"][2035] == pytest.approx(17_000)
    assert fleet["low"][2030] == pytest.approx(17_000 * 0.0424)
    assert (fleet["low"].loc[2026:] < fleet["central"].loc[2026:]).all()
    assert (fleet["central"].loc[2026:] < fleet["high"].loc[2026:]).all()


def test_tanks_per_vehicle():
    table = pd.read_csv(H2POWER_FILE)
    expected = table["vehicle_type"].map({"light truck": 2, "heavy truck": 6, "Toyota car": 3})
    # Vehicles and tanks are rounded separately
    assert (table["hydrogen_tanks"] - table["vehicles"] * expected).abs().max() <= 3
    assert table["vehicles"].ge(0).all()


def test_each_assumption_has_a_source():
    table = pd.read_csv(h2power.H2POWER_ASSUMPTIONS_FILE)
    assert table.notna().all(axis=None)
    assert set(table["type"]) == {"fact", "assumption"}
