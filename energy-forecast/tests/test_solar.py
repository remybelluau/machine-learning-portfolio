"""The height of the sun decides which half-hours are scored. Leaks are tested in test_known and test_models."""
import numpy as np
import pandas as pd
import pytest

from known import known_at_nine
from rules import SOLAR_RULES
from score_rules import NO_WEATHER
from solar import forecast_month, sun_height


@pytest.mark.parametrize("day, highest, daylight_hours", [
    ("2025-06-21", 90 - 35.69 + 23.44, 14.6),   # summer solstice
    ("2025-12-22", 90 - 35.69 - 23.44, 9.75),
    ("2025-03-20", 90 - 35.69, 12.1),
])
def test_height_of_the_sun(day, highest, daylight_hours):
    height = sun_height(pd.date_range(day, periods=48, freq="30min"))
    assert height.max() == pytest.approx(highest, abs=1)
    assert (height > 0).sum() / 2 == pytest.approx(daylight_hours, abs=0.6)
    assert height.argmax() in (22, 23)  # solar noon is close to 11:41 in Tokyo, not 12:00


def test_simple_rules_stop_two_days_before():
    index = pd.date_range("2025-04-01", "2025-05-31 23:30", freq="30min", name="start")
    table = pd.DataFrame({"solar": index.day.astype(float)}, index)
    known = known_at_nine(pd.Timestamp("2025-05-20"), table, NO_WEATHER)
    assert set(SOLAR_RULES["last_known_day"](known, "solar")) == {18}
    assert set(SOLAR_RULES["average_of_last_week"](known, "solar")) == {15}  # 12 to 18


def test_never_below_zero_and_no_leak():
    index = pd.date_range("2025-01-01", "2025-05-31 23:30", freq="30min", name="start")
    random = np.random.default_rng(0)
    x = pd.DataFrame({"slot": (index.hour * 2 + index.minute // 30), "radiation": random.uniform(0, 100, len(index))}, index)
    y = pd.Series(np.maximum(x["radiation"] * 10 - 500, 0), index)
    fold = tuple(pd.to_datetime(["2025-04-29", "2025-05-01", "2025-05-03"]))
    false = y.copy()
    false.loc["2025-04-30":] = -999_999.0
    result = forecast_month((x, y, fold))
    assert (result >= 0).all().all()
    pd.testing.assert_frame_equal(forecast_month((x, false, fold)), result)
