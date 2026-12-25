"""The probability of a very high peak uses nothing after 9:00 the day before, and levels known before the season."""
import numpy as np
import pandas as pd
import pytest

import tepco_hourly
from peak import METHODS, daily_peak, probabilities, reference_days


@pytest.fixture(scope="module")
def data():
    days = pd.date_range("2022-01-01", "2025-11-30")
    random = np.random.default_rng(0)
    forecast = pd.Series(random.normal(40_000, 3_000, len(days)), days)
    # The error does not depend on the forecast, as in the real data (checked: slopes from -0.04 to 0.09).
    return forecast, forecast + random.normal(0, 1_000, len(days))


def test_the_future_changes_nothing(data):
    forecast, peaks = data
    day = pd.Timestamp("2025-01-15")
    false = peaks.copy()
    false.loc["2025-01-14":] = 999_999.0
    assert probabilities(day, forecast, false) == probabilities(day, forecast, peaks)
    changed = peaks.copy()
    changed.loc["2025-01-13"] += 50_000  # the last known day is used
    assert probabilities(day, forecast, changed)["normal curve"] != probabilities(day, forecast, peaks)["normal curve"]


def test_the_level_comes_from_the_two_winters_before(data):
    days = reference_days(data[1], pd.Timestamp("2024-12-05")).index
    assert (days.min(), days.max(), len(days)) == (pd.Timestamp("2022-12-01"), pd.Timestamp("2024-02-29"), 90 + 91)
    assert set(days.month) == {12, 1, 2}


def test_probabilities_are_honest_on_made_up_data(data):
    forecast, peaks = data
    days = pd.date_range("2024-12-01", "2025-11-30")
    table = pd.DataFrame([probabilities(day, forecast, peaks) for day in days], days)
    event = peaks[days] > table["level"]
    for method in METHODS:
        assert table[method].between(0, 1).all()
        assert table[method].sum() == pytest.approx(event.sum(), abs=8)
        assert ((table[method] - event) ** 2).mean() < 0.6 * ((table["usual frequency"] - event) ** 2).mean()


def test_peak_is_the_highest_hour():
    index = pd.date_range("2025-01-01", periods=48, freq="30min")
    values = pd.Series(10.0, index)
    values.iloc[[20, 21, 30]] = 20, 30, 40  # the hour of 10:00 has an average of 25, as the hour of 15:00
    values.iloc[31] = 12
    assert daily_peak(values).tolist() == [26]


def test_hourly_file(tmp_path):
    text = "単位[万kWh]\nDATE,TIME,東京エリア需要,供給力\n,,,原子力\n2023/4/1,0:00,\"2,338\",0\n2023/4/1,1:00,2246,0\n"
    path = tmp_path / "area-2023.csv"
    path.write_bytes(text.encode("cp932"))
    assert tepco_hourly.read_year(path).tolist() == [23_380, 22_460]
    path.write_bytes(text.replace("万kWh", "MW").encode("cp932"))
    with pytest.raises(ValueError):
        tepco_hourly.read_year(path)
