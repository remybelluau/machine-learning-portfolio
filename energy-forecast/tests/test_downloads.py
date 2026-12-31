"""Downloads: a lost connection is tried again, a real refusal is not, and a long failure stops early."""
import urllib.error

import pandas as pd
import pytest

import collect_weather
import patient

TIMEOUT = urllib.error.URLError(TimeoutError("The handshake operation timed out"))  # seen on GitHub, 28 December 2026


@pytest.fixture(autouse=True)
def waits(monkeypatch):
    """No real wait in the tests: they are only written down."""
    waits = []
    monkeypatch.setattr(patient.time, "sleep", waits.append)
    return waits


def answers(*results):
    results = iter(results)

    def fetch(url):
        result = next(results)
        if isinstance(result, Exception):
            raise result
        return result
    return fetch


def refusal(code):
    return urllib.error.HTTPError("https://example.org", code, "", {}, None)


@pytest.mark.parametrize("error", [TIMEOUT, TimeoutError(), ConnectionResetError(), refusal(503)])
def test_a_lost_connection_is_tried_again(error, waits):
    assert patient.get("url", answers(error, error, b"file")) == b"file"
    assert waits == list(patient.WAITS[:2])


def test_it_gives_up_with_the_real_error(waits):
    with pytest.raises(urllib.error.URLError, match="handshake"):
        patient.get("url", answers(*[TIMEOUT] * (len(patient.WAITS) + 1)))
    assert waits == list(patient.WAITS)


@pytest.mark.parametrize("code", [404, 429])
def test_a_real_refusal_is_not_tried_again(code, waits):
    with pytest.raises(urllib.error.HTTPError):
        patient.get("url", answers(refusal(code), b"file"))
    assert waits == []


def test_weather_stops_early_and_goes_on_the_next_time(tmp_path, monkeypatch):
    monkeypatch.setattr(collect_weather, "FOLDER", tmp_path)
    monkeypatch.setattr(collect_weather.weather, "FIRST_DAY", "2026-01-01")
    asked, blocked = [], True

    def forecast_for(day, fetch):
        asked.append(day)
        if blocked and day <= pd.Timestamp("2026-03-20"):  # the most recent days come first
            raise TIMEOUT
        return pd.DataFrame({"time": [day]})

    monkeypatch.setattr(collect_weather.weather, "forecast_for", forecast_for)
    with pytest.raises(urllib.error.URLError):
        collect_weather.collect("2026-03-31")
    kept = len(list(tmp_path.glob("*.csv")))
    assert kept == 11 and len(asked) < 30  # not the 90 days one after the other

    asked.clear()
    blocked = False
    collect_weather.collect("2026-03-31")
    assert len(asked) == 90 - kept and len(list(tmp_path.glob("*.csv"))) == 90
