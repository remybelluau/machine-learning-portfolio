"""The intervals use only errors already known at 9:00 the day before, and keep their promise on made-up data."""
import numpy as np
import pandas as pd
import pytest

from features import half_hours
from intervals import METHODS, known_quantile, make_intervals, score

DAYS = pd.date_range("2024-09-01", "2025-11-30")


@pytest.fixture(scope="module")
def data():
    """Forecast always 30,000. True error: normal, 1,000 MW. The learned limits are much too narrow, on purpose."""
    index = pd.DatetimeIndex(np.concatenate([half_hours(day) for day in DAYS]))
    y = pd.Series(30_000 + np.random.default_rng(0).normal(0, 1_000, len(index)), index)
    table = pd.DataFrame({"forecast": 30_000.0}, index)
    for level, width in ((80, 500.0), (95, 800.0)):
        table[f"low_{level}"], table[f"high_{level}"] = 30_000 - width, 30_000 + width
    return table, y


def test_the_future_changes_nothing(data):
    table, y = data
    false = y.copy()
    false.loc["2025-05-06":] = -999_999.0  # at 9:00 on 6 May, that day is not finished
    expected = make_intervals(table, y, "2025-05-07", "2025-05-07")
    pd.testing.assert_frame_equal(make_intervals(table, false, "2025-05-07", "2025-05-07"), expected)
    assert len(expected) == 48 * len(METHODS) * 2


def test_the_last_known_day_is_used(data):
    table, y = data
    changed = y.copy()
    changed.loc["2025-05-05"] += 50_000
    before, after = (make_intervals(table, truth, "2025-05-07", "2025-05-07") for truth in (y, changed))
    assert (after["low"] < before["low"])[before["method"] == "past errors"].any()


def test_the_promise_is_kept(data):
    table, y = data
    result = score(make_intervals(table, y, "2024-12-01", "2025-11-30"), y).groupby(["method", "level"])["inside"].mean()
    for method in ("past errors", "corrected quantiles"):
        assert result[method, 80] == pytest.approx(80, abs=2)
        assert result[method, 95] == pytest.approx(95, abs=2)
    assert result["quantiles", 80] < 45  # the narrow limits are seen as such


def test_the_size_of_the_misses():
    days = pd.date_range("2025-01-01", periods=100)
    misses = pd.DataFrame(np.tile(np.arange(100.0)[:, None], 48), days)
    # 5 April is day 94. The last 90 known days are 4 January (3) to 3 April (92).
    assert (known_quantile(misses, pd.Timestamp("2025-04-05"), 80) == 3 + 73 - 1).all()  # rank 73 = 91 x 0.80, rounded up
    with pytest.raises(ValueError):
        known_quantile(misses, pd.Timestamp("2025-03-01"), 80)


def test_interval_score():
    start = pd.to_datetime(["2025-05-07 00:00", "2025-05-07 00:30"])
    limits = pd.DataFrame({"start": start, "method": "a", "level": 80, "low": 100.0, "high": 200.0})
    result = score(limits, pd.Series([150.0, 230.0], start))
    assert result["inside"].tolist() == [100, 0]
    assert result["score"].tolist() == pytest.approx([100, 100 + 10 * 30])
