"""The effect of the closures: found when it exists, absent when it does not, and never learned on the scored days."""
import re
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import closures
import history
from days import is_off

SRC = Path(__file__).resolve().parents[1] / "src"


def made_up(drop=0.0, dates=("08-10", "08-17")) -> pd.DataFrame:
    """Eight years that follow exactly the kind of ordinary day the study assumes, plus a drop on some dates."""
    days = pd.date_range("2016-04-02", "2024-01-31")
    rng = np.random.default_rng(1)
    warm = 16 - 12 * np.cos(2 * np.pi * (days.day_of_year - 30) / 365) + rng.normal(0, 2, len(days))
    table = pd.DataFrame({"cooling": np.clip(warm - 24, 0, None), "heating": np.clip(16 - warm, 0, None)}, days)
    table["humid"] = table["cooling"] * rng.uniform(0.5, 0.9, len(days))
    table["cooling_before"], table["heating_before"] = table["cooling"].shift(1), table["heating"].shift(1)
    table["off"] = [is_off(day) for day in days]
    level = 10.4 + 0.02 * table["cooling"] + 0.01 * table["heating"] - 0.12 * table["off"] + rng.normal(0, 0.01, len(days))
    level += np.log(1 - drop) * history.between(days.strftime("%m-%d"), *dates)
    table["demand"] = np.exp(level)
    return table.dropna()


def test_a_drop_is_found_with_its_size():
    result = history.gaps(made_up(0.10), "Obon")
    found = history.by_period(result, history.PERIODS["Obon"]).set_index(["period", "days"])
    assert found.loc[("13 to 16 August", "off"), "gap_pct"] == pytest.approx(-10, abs=1)
    assert found.loc[("6 to 9 August", "working"), "gap_pct"] == pytest.approx(0, abs=1)
    check = history.leave_one_out(result)
    assert check["after_pct"].mean() < check["before_pct"].mean() / 2


@pytest.mark.parametrize("name", list(history.BREAKS))
def test_nothing_is_invented_without_a_drop(name):
    found = history.by_period(history.gaps(made_up(), name), history.PERIODS[name])
    assert found["gap_pct"].abs().max() < 1.5


def test_a_change_during_the_break_does_not_move_the_ordinary_days():
    first, second = (history.gaps(made_up(drop), "Obon") for drop in (0.0, 0.5))
    learned = first["learned"]
    np.testing.assert_allclose(first.loc[learned, "gap"], second.loc[learned, "gap"], atol=1e-8)


def test_the_year_left_out_is_not_used():
    result = history.gaps(made_up(0.10), "Obon")
    changed = result.copy()
    changed.loc[changed["year"] == 2020, "gap"] = -80
    others = history.effect_of_dates(result[result["year"] != 2020])
    pd.testing.assert_frame_equal(others, history.effect_of_dates(changed[changed["year"] != 2020]))


def test_dates_from_december_to_january():
    assert history.between(["12-23", "12-24", "01-08", "01-09"], "12-24", "01-08").tolist() == [False, True, True, False]


def test_the_history_stops_before_the_demand_models_start():
    days = pd.read_csv(closures.FILE.parent / "closure_days.csv", parse_dates=["day"])["day"]
    assert days.max() < pd.Timestamp("2024-03-14")


def test_effect_depends_only_on_the_date():
    assert closures.effect(pd.Timestamp("2025-10-15")) == 1
    assert closures.effect(pd.Timestamp("2025-08-12")) < 1
    index = pd.date_range("2025-08-12", periods=48, freq="30min")
    assert len(set(closures.effect_of(index))) == 1
