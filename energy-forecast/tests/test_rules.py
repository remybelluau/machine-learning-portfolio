import numpy as np
import pandas as pd
import pytest

from days import is_off
from score_rules import day_errors


@pytest.mark.parametrize("day, off", [
    ("2025-08-14", True),   # Obon, a Thursday
    ("2025-01-02", True),   # New Year break
    ("2025-11-24", True),   # holiday moved to Monday
    ("2025-11-22", True),   # Saturday
    ("2025-11-25", False),
])
def test_days_off(day, off):
    assert is_off(pd.Timestamp(day)) is off


def test_errors_of_one_day():
    actual = np.full(48, 100.0)
    actual[28] = 200.0        # peak at 14:00
    forecast = np.full(48, 110.0)
    forecast[30] = 180.0      # peak at 15:00
    errors = day_errors(actual, forecast)
    assert errors["mae_mw"] == pytest.approx((46 * 10 + 90 + 80) / 48)
    assert errors["mape_pct"] == pytest.approx((46 * 10 + 45 + 80) / 48)
    assert errors["peak_error_mw"] == 20
    assert errors["peak_time_error_h"] == 1
