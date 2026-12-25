"""The weather that really happened must stay out of the forecasts."""
import re
from pathlib import Path

import pandas as pd
import pytest

from collect_observed import read_station_page
from weather_quality import temperature_errors, with_weather

SRC = Path(__file__).resolve().parents[1] / "src"


def test_no_forecasting_file_reads_the_observed_weather():
    """`history.py` reads it too, but only until March 2024, before the first day of the demand models."""
    users = {path.name for path in SRC.glob("*.py") if re.search(r'"observed"|era5|jma_daily', path.read_text(encoding="utf-8"), re.I)}
    assert users == {"collect_observed.py", "weather_quality.py", "history.py"}
    assert 'glob("era5_20*.csv")' in (SRC / "history.py").read_text(encoding="utf-8")
    assert '"2024-03-15")' in (SRC / "collect_observed.py").read_text(encoding="utf-8")
    importers = {path.name for path in SRC.glob("*.py") if re.search(r"import weather_quality|from weather_quality", path.read_text(encoding="utf-8"))}
    assert importers == set()


def test_station_page():
    row = "<tr class=\"mtx\"><td><a>{}</a></td>" + "<td>1</td>" * 5 + "<td>{}</td><td>9</td><td>9</td></tr>"
    page = "気温" + row.format(1, "26.4") + row.format(2, "-0.5 )") + row.format(3, "///")
    values = read_station_page(page)
    assert (values[1], values[2]) == (26.4, -0.5) and pd.isna(values[3])
    with pytest.raises(ValueError):
        read_station_page("error")


def test_sign_of_the_temperature_error():
    index = pd.date_range("2025-07-01", periods=48, freq="30min")
    table = temperature_errors(pd.Series(34.0, index), pd.Series(30.0, index))
    assert (table["bias"] == 4).all() and (table["above_3_degrees_pct"] == 100).all()  # forecast too hot


def test_missing_weather_is_refused():
    index = pd.date_range("2025-07-01", periods=2, freq="30min")
    x = pd.DataFrame({"temperature_2m": [1.0, 2.0]}, index)
    weather = pd.DataFrame(30.0, index[:1], ["temperature_2m", "relative_humidity_2m", "shortwave_radiation", "cloud_cover"])
    with pytest.raises(ValueError):
        with_weather(x, weather)
