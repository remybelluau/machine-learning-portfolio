"""The training must not see the days it is scored on."""
import numpy as np
import pandas as pd
import pytest

from compare_models import compare, interval
from features import half_hours
from models import MODELS
from validate import folds, forecast_month, rolling_forecast

FOLD = tuple(pd.to_datetime(["2025-04-29", "2025-05-01", "2025-05-31"]))


@pytest.fixture(scope="module")
def data():
    """Demand made up from two inputs, plus a little noise."""
    days = pd.date_range("2025-01-01", "2025-05-31")
    index = pd.DatetimeIndex(np.concatenate([half_hours(day) for day in days]))
    random = np.random.default_rng(0)
    x = pd.DataFrame({"slot": np.tile(np.arange(48), len(days)), "weekday": index.day_of_week,
                      "heating": random.uniform(0, 10, len(index)), "off": (index.day_of_week >= 5).astype(float)}, index)
    y = 30_000 + 100 * x["slot"] + 500 * x["heating"] - 3_000 * x["off"] + random.normal(0, 50, len(index))
    return x, y


def test_every_month_is_forecast_once_from_the_past():
    months = list(folds())
    scored = [day for _, start, end in months for day in pd.date_range(start, end)]
    assert scored == list(pd.date_range("2024-12-01", "2025-11-30"))
    # At 9:00 on 31 March, 31 March is not finished: the model of April stops at 30 March.
    assert (pd.Timestamp("2025-03-30"), pd.Timestamp("2025-04-01"), pd.Timestamp("2025-04-30")) in months


@pytest.mark.parametrize("name", MODELS)
def test_the_scored_days_change_nothing(data, name):
    x, y = data
    false = y.copy()
    false.loc["2025-04-30":] = -999_999.0  # the day before the first forecast is not finished either
    expected = forecast_month(MODELS[name], x, y, FOLD)
    pd.testing.assert_series_equal(forecast_month(MODELS[name], x, false, FOLD), expected)
    assert len(expected) == 31 * 48 and expected.notna().all()


@pytest.mark.parametrize("name", MODELS)
def test_the_last_training_day_is_used(data, name):
    """Without this, the test above could pass with a model that stops too early."""
    x, y = data
    changed = y.copy()
    changed.loc["2025-04-29"] += 20_000
    assert (forecast_month(MODELS[name], x, changed, FOLD) != forecast_month(MODELS[name], x, y, FOLD)).any()


@pytest.mark.parametrize("name", MODELS)
def test_the_models_find_a_simple_pattern(data, name):
    x, y = data
    error = (rolling_forecast(MODELS[name], x, y, [FOLD]) - y["2025-05-01":]).abs().mean()
    assert error < 400  # noise 40, demand from 27,000 to 40,000


def test_gain_and_interval():
    days = pd.date_range("2025-01-01", periods=70)
    errors = pd.concat([pd.DataFrame({"day": days, "rule": "a", "mae_mw": 100.0}),
                        pd.DataFrame({"day": days, "rule": "b", "mae_mw": 130.0})])
    row = compare(errors, [("a", "b")]).iloc[0]
    assert (row["gain_mw"], row["low_95"], row["high_95"], row["days_better_pct"]) == (30, 30, 30, 100)
    with pytest.raises(SystemExit):
        compare(errors.iloc[:-1], [("a", "b")])


def test_the_interval_contains_the_truth_about_95_times_in_100():
    """Made-up years where each day resembles the day before, as real errors do. The true average is 0."""
    random, hits = np.random.default_rng(0), 0
    for _ in range(200):
        noise = random.normal(0, 100, 366)
        low, high = interval(noise[1:] + 0.5 * noise[:-1], draws=500)
        hits += low < 0 < high
    assert 0.88 <= hits / 200 <= 0.99
