"""The daily forecast: honest time stamps, nothing rewritten, nothing from the future."""
import numpy as np
import pandas as pd
import pytest

import forecast_daily as daily
from features import PEOPLE
from weather import VARIABLES, run_for

DAY = pd.Timestamp("2026-09-10")


def test_kind_depends_on_the_time_it_was_made():
    assert daily.kind_of(DAY, pd.Timestamp("2026-09-09 09:20")) == "live"
    assert daily.kind_of(DAY, pd.Timestamp("2026-09-09 10:00")) == "late"
    assert daily.kind_of(DAY, pd.Timestamp("2026-09-10 00:00")) == "rebuilt"
    with pytest.raises(ValueError):
        daily.kind_of(DAY, pd.Timestamp("2026-09-09 08:59"))


def made_up(last_known="2026-09-13 23:30"):
    index = pd.date_range("2026-04-01", last_known, freq="30min", name="start")
    random = np.random.default_rng(0)
    return pd.DataFrame({name: random.uniform(20_000, 40_000, len(index)) for name in ("demand", "solar")}, index)


def test_ready_only_when_the_morning_is_published():
    table = made_up()
    assert daily.is_ready(table.loc[:"2026-09-09 07:30"], DAY)
    assert not daily.is_ready(table.loc[:"2026-09-09 07:00"], DAY)
    table.loc["2026-09-08 12:00", "solar"] = np.nan
    assert not daily.is_ready(table, DAY)


@pytest.fixture
def no_model(monkeypatch):
    """The models are replaced by a constant, to test what is around them."""
    def forecast_days(data, days, workers=1):
        index = pd.date_range(days[0], periods=48 * len(days), freq="30min", name="start")
        columns = {f"{target}_{name}": 30_000.0 + shift for target in ("demand", "solar")
                   for name, shift in {"forecast": 0, "low_80": -2_000, "high_80": 2_000, "low_95": -4_000, "high_95": 4_000}.items()}
        return pd.DataFrame(columns, index)

    monkeypatch.setattr(daily, "forecast_days", forecast_days)
    monkeypatch.setattr(daily, "prepare", lambda *arguments: None)
    monkeypatch.setattr(daily.peak, "reference_days", lambda peaks, day: peaks.loc[:"2026-05-31"].set_axis(
        pd.date_range(f"{day.year}-{day.month:02d}-01", periods=61, freq="2h")))
    days = pd.date_range("2026-08-25", "2026-09-14")
    parts = [pd.DataFrame({"time": pd.date_range(day, periods=24, freq="h"), "point": point, **{name: 20.0 for name in VARIABLES}},
                          pd.DatetimeIndex([run_for(day)] * 24)) for day in days for point in PEOPLE]
    return pd.concat(parts).sort_index()


def contents(folder):
    return {path.name: path.read_bytes() for path in folder.rglob("*.csv")}


def test_log_only_grows(no_model, tmp_path):
    first = daily.update(made_up("2026-09-09 08:00"), no_model, DAY, pd.Timestamp("2026-09-09 09:10"), tmp_path)
    assert first[-1] == DAY
    before = contents(tmp_path)
    days = daily.read_days(tmp_path / "days.csv")
    assert days["kind"].iloc[-1] == "live" and set(days["kind"].iloc[:-2]) == {"rebuilt"}
    assert daily.read_days(tmp_path / "scores.csv").index.max() == pd.Timestamp("2026-09-08")  # the 9th is not over

    daily.update(made_up("2026-09-09 08:00"), no_model, DAY, pd.Timestamp("2026-09-09 09:40"), tmp_path)
    assert contents(tmp_path) == before  # a second run the same morning writes nothing

    # Two mornings were missed: the days between are rebuilt, the next one is live, and the past stays the same.
    new = daily.update(made_up("2026-09-12 08:00"), no_model, pd.Timestamp("2026-09-13"), pd.Timestamp("2026-09-12 09:10"), tmp_path)
    assert [f"{day:%d}" for day in new] == ["11", "12", "13"]
    assert daily.read_days(tmp_path / "days.csv")["kind"].iloc[-3:].tolist() == ["rebuilt", "rebuilt", "live"]
    after = contents(tmp_path)
    assert all(after[name].startswith(content) for name, content in before.items())


def test_a_later_correction_does_not_change_a_score(no_model, tmp_path):
    daily.update(made_up(), no_model, DAY, pd.Timestamp("2026-09-09 09:10"), tmp_path)
    before = daily.read_days(tmp_path / "scores.csv")
    corrected = made_up() + 1_000
    daily.update(corrected, no_model, pd.Timestamp("2026-09-11"), pd.Timestamp("2026-09-10 09:10"), tmp_path)
    pd.testing.assert_frame_equal(daily.read_days(tmp_path / "scores.csv").loc[before.index], before)


def test_limits_do_not_use_the_future(no_model):
    days = pd.date_range("2026-06-01", DAY)
    learned = daily.forecast_days(None, days)
    table, changed = made_up(), made_up()
    changed.loc["2026-09-09":] = -999_999.0  # not a complete day at 9:00
    target = pd.DatetimeIndex([DAY])
    pd.testing.assert_frame_equal(daily.add_limits(learned, table, target), daily.add_limits(learned, changed, target))


def test_columns_that_change_are_refused(tmp_path):
    table = pd.DataFrame({"a": [1]}, pd.Index(["x"], name="day"))
    daily.add_lines(table, tmp_path / "log.csv", 0)
    with pytest.raises(SystemExit):
        daily.add_lines(table.rename(columns={"a": "b"}), tmp_path / "log.csv", 0)
