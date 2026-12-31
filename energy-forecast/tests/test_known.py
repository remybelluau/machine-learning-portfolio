"""Data leaks: whatever happens after 9:00 the day before must change nothing.

The limits are written here in full, on purpose: if a delay is changed by mistake in src/, these tests fail.
"""
import numpy as np
import pandas as pd
import pytest

from features import PEOPLE, area_weather, build
from known import known_at_nine
from rules import RULES, SOLAR_RULES
from weather import VARIABLES

DAYS = pd.to_datetime(["2025-01-06", "2025-05-07", "2025-08-14", "2025-11-26"])  # after New Year, holidays, Obon, plain


def made_up_tepco():
    index = pd.date_range("2024-12-01", "2025-11-30 23:30", freq="30min", name="start")
    random = np.random.default_rng(0)
    return pd.DataFrame({name: random.uniform(1_000, 50_000, len(index)) for name in ("demand", "solar")}, index)


def made_up_weather(days):
    """Three runs for each day: 12:00 UTC two days before (the good one), then two that come out too late."""
    random = np.random.default_rng(1)
    parts = []
    earlier = [day - pd.Timedelta(days=back) for day in days for back in (1, 2, 7)]
    for day in sorted({*days, *earlier}):
        for hours_before in (36, 30, 12):
            for point in PEOPLE:
                table = pd.DataFrame({"time": pd.date_range(day, periods=24, freq="h"), "point": point})
                table[VARIABLES] = random.uniform(0, 30, (24, len(VARIABLES)))
                parts.append(table.set_index(pd.DatetimeIndex([day - pd.Timedelta(hours=hours_before)] * 24, name="run_utc")))
    return pd.concat(parts).sort_index()


@pytest.fixture(scope="module")
def tables():
    return made_up_tepco(), made_up_weather(DAYS)


def everything(day, tepco, weather):
    """All the inputs and all the rules, for every target."""
    known = known_at_nine(day, tepco, weather)
    result = build(known)
    for name, rule in (RULES | SOLAR_RULES).items():
        for target in ("demand", "solar"):
            result[f"{name}_{target}"] = rule(known, target)
    return result


@pytest.mark.parametrize("day", DAYS)
def test_the_future_changes_nothing(tables, day):
    tepco, weather = tables
    nine = day - pd.Timedelta(hours=15)
    false_tepco, false_weather = tepco.copy(), weather.copy()
    false_tepco.loc[nine - pd.Timedelta(hours=1):] = -999_999.0  # 8:00 to 8:30 is published until 9:30
    late = false_weather.index + pd.Timedelta(hours=9 + 6) >= nine  # Japan time + time to calculate
    false_weather.loc[late, VARIABLES] = -999_999.0
    assert late.any()
    expected = everything(day, tepco, weather)
    assert expected.notna().all().all()
    pd.testing.assert_frame_equal(everything(day, false_tepco, false_weather), expected)


@pytest.mark.parametrize("day", DAYS)
def test_the_last_known_values_are_used(tables, day):
    """Without this, the test above could pass with inputs that use nothing at all."""
    tepco, weather = tables
    changed = tepco.copy()
    changed.loc[day - pd.Timedelta(hours=16.5)] *= 2  # 7:30 the day before
    before, after = everything(day, tepco, weather), everything(day, changed, weather)
    assert (before["demand_this_morning"] != after["demand_this_morning"]).all()
    changed = weather.copy()
    changed.loc[day - pd.Timedelta(hours=36), VARIABLES] += 5
    assert (everything(day, tepco, changed)["temperature_2m"] > before["temperature_2m"]).all()


def test_similar_day_rule_never_uses_the_day_before(tables):
    tepco, weather = tables
    # Wednesday 26 November 2025: Monday 24 was a holiday, Tuesday 25 is not finished, so Friday 21.
    values = RULES["last_similar_day"](known_at_nine(pd.Timestamp("2025-11-26"), tepco, weather))
    assert values.tolist() == tepco.loc["2025-11-21", "demand"].tolist()


def test_weather_time_stamps():
    day = pd.Timestamp("2025-05-07")
    hours = pd.date_range(day, periods=24, freq="h")
    parts = [pd.DataFrame({"time": hours, "point": point, "temperature_2m": np.arange(24.0), "cloud_cover": 1.0,
                           "relative_humidity_2m": 1.0, "shortwave_radiation": np.arange(24.0)}) for point in PEOPLE]
    table = area_weather(pd.concat(parts), day)
    assert table.loc["2025-05-07 12:00", "temperature_2m"] == pytest.approx(12)
    assert table.loc["2025-05-07 12:30", "temperature_2m"] == pytest.approx(12.5)
    # Average from 12:00 to 13:00, stamped 13:00
    assert table.loc["2025-05-07 12:00":"2025-05-07 12:30", "shortwave_radiation"].tolist() == pytest.approx([13, 13])
    assert table.notna().all().all()


def test_a_missing_place_gives_no_average():
    day = pd.Timestamp("2025-05-07")
    weather = made_up_weather([day])
    weather = weather[weather["point"] != "Kofu"]
    assert area_weather(weather[weather.index == weather.index.min()], day)["temperature_2m"].isna().all()


def test_the_weather_of_the_days_before(tables):
    """Each day before uses the run made for it, never a later one that knew more."""
    day = pd.Timestamp("2025-05-07")
    known = known_at_nine(day, *tables)
    for back in (1, 2, 7):
        assert known.earlier[back].index.unique().tolist() == [day - pd.Timedelta(days=back, hours=36)]
        assert known.earlier[back]["time"].dt.normalize().unique().tolist() == [day - pd.Timedelta(days=back)]


def test_heat_of_the_last_24_hours():
    day = pd.Timestamp("2025-08-06")
    parts = []
    for back, temperature in [(0, 34.0), (1, 26.0), (2, 25.0), (7, 10.0)]:  # needs: 10, 2 and 1 above 24, 6 below 16
        date = day - pd.Timedelta(days=back)
        for point in PEOPLE:
            table = pd.DataFrame({"time": pd.date_range(date, periods=24, freq="h"), "point": point, "temperature_2m": temperature,
                                  "relative_humidity_2m": 50.0, "cloud_cover": 0.0, "shortwave_radiation": 0.0})
            parts.append(table.set_index(pd.DatetimeIndex([date - pd.Timedelta(hours=36)] * 24, name="run_utc")))
    x = build(known_at_nine(day, made_up_tepco(), pd.concat(parts).sort_index()))
    assert x["cooling_last_24h"].iloc[0] == pytest.approx((47 * 2 + 10) / 48)
    assert x["cooling_last_24h"].iloc[-1] == pytest.approx(10)
    assert (x["cooling_2d_ago"] == 1).all() and (x["heating_7d_ago"] == 6).all() and (x["heating_2d_ago"] == 0).all()
    assert x["humid_heat"].to_numpy() == pytest.approx(5)


def test_the_history_stops_at_the_last_published_half_hour(tables):
    known = known_at_nine(pd.Timestamp("2025-05-07"), *tables)
    # 7:30 to 8:00 is published at 9:00 at the latest. 8:00 to 8:30 is not.
    assert known.history.index[-1] == pd.Timestamp("2025-05-06 07:30")
    assert known.weather.index.unique().tolist() == [pd.Timestamp("2025-05-05 12:00")]
