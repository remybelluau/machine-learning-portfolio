"""The models, the test on the past and the forecasts."""

import numpy as np
import pandas as pd
import pytest

import analysis
import backtest
import forecast
from config import ANOMALIES_FILE, FORECASTS_FILE, SCORES_FILE
from models import MODELS, seasonal_naive

NO_SHOCK = pd.DataFrame({"start": pd.Series(dtype="datetime64[us]"), "end": pd.Series(dtype="datetime64[us]")})
NAMES = ["Toyota | production | Japan", "Honda | production | Japan"]


@pytest.fixture(scope="module")
def history():
    """Two made-up series with a season, a little noise and no trend."""
    months = pd.date_range("2019-01-01", periods=72, freq="MS")
    season = 1 + 0.2 * np.sin(2 * np.pi * months.month / 12)
    noise = np.random.default_rng(0).normal(1, 0.02, (72, 2))
    return pd.DataFrame(noise * season.to_numpy()[:, None] * [100_000, 5_000], index=months, columns=NAMES)


@pytest.mark.parametrize("name", MODELS)
def test_models_learn_a_simple_season(history, name):
    past, future = history.iloc[:60], history.iloc[60:]
    result = MODELS[name](past, 12, NO_SHOCK)
    assert result.index.equals(future.index) and list(result) == NAMES
    assert (result / future - 1).abs().mean().max() < 0.08


def test_seasonal_naive_repeats_last_year(history):
    result = seasonal_naive(history, 14, NO_SHOCK)
    assert result.iloc[:12].to_numpy().tolist() == history.iloc[-12:].to_numpy().tolist()
    assert result.iloc[12].tolist() == history.iloc[-12].tolist()


@pytest.mark.parametrize("name", ["ETS", "SARIMA", "LightGBM"])
def test_models_do_not_see_the_future(history, name):
    """The same past gives the same forecast, whatever happens next."""
    changed = history.copy()
    changed.iloc[60:] *= 10
    first, second = (MODELS[name](table.loc[:history.index[59]], 12, NO_SHOCK) for table in (history, changed))
    pd.testing.assert_frame_equal(first, second)


def test_selection_is_finished_before_the_test_starts():
    assert backtest.SELECTION.max() + pd.DateOffset(months=backtest.HORIZON) <= backtest.TEST.min()


def test_scores():
    table = pd.DataFrame({"model": "A", "block": "test", "series": "s", "origin": 1,
                          "forecast": [110.0, 90.0], "actual": [100.0, 100.0]})
    result = backtest.scores(table, ["model"]).loc["A"]
    assert result.tolist() == pytest.approx([10, 10, 0])


def test_one_off_event_is_found_then_replaced(history):
    table = history.copy()
    event = table.index[50]
    table.loc[event, NAMES[0]] *= 0.3
    breaks = pd.DataFrame([{"start": event, "end": event, "maker": "Toyota", "indicator": "production",
                            "region": "Japan", "type": "one-off", "cause": "Test"}])
    anomalies = forecast.find_anomalies(table, breaks)
    assert anomalies.loc[anomalies["one_off"], "month"].tolist() == [event]
    cleaned = forecast.remove_one_off(table, anomalies)
    assert cleaned.loc[event, NAMES[0]] == pytest.approx(history.loc[event, NAMES[0]], rel=0.1)
    assert cleaned.drop(index=event).equals(table.drop(index=event))


def test_forecast_file_is_complete_and_consistent():
    table = pd.read_csv(FORECASTS_FILE, parse_dates=["last_known_month", "month"])
    series = analysis.forecast_series(analysis.load_volumes())
    assert len(table) == 24 * len(series.columns)
    assert (table["last_known_month"] == series.index[-1]).all(), "run python src/forecast.py"
    assert (table["low_scenario"] <= table["central"]).all() and (table["central"] <= table["high_scenario"]).all()
    first_year = table[table["interval_low"].notna()]
    assert len(first_year) == len(table) / 2
    assert (first_year["interval_low"] <= first_year["central"]).all()
    assert (first_year["central"] <= first_year["interval_high"]).all()


def test_chosen_model_is_the_best_of_the_selection_block():
    scores = pd.read_csv(SCORES_FILE)
    selection = scores[scores["block"] == "selection"].set_index("model")
    assert selection.index[selection["chosen"]].tolist() == [selection["mape"].idxmin()]


def test_shocks_are_the_market_wide_events():
    assert len(analysis.market_shocks(analysis.load_breaks())) == 2
    assert pd.read_csv(ANOMALIES_FILE)["one_off"].sum() == 2
