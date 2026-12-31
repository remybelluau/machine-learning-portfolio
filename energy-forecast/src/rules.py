"""Simple rules. A model is only useful if it beats the best of them."""
import numpy as np
import pandas as pd

from days import is_off
from features import DAY, same_slots
from known import Known


def last_week(known: Known, target: str = "demand") -> np.ndarray:
    """Same time, seven days before."""
    return same_slots(known.history[target], known.day, 7)


def last_similar_day(known: Known, target: str = "demand") -> np.ndarray:
    """Same time, last complete day of the same kind (working or off). The day before is not complete at 9:00."""
    kind = is_off(known.day)
    for back in range(2, 15):
        if is_off(known.day - back * DAY) == kind:
            values = same_slots(known.history[target], known.day, back)
            if not np.isnan(values).any():
                return values
    return np.full(48, np.nan)


def average_of_last_week(known: Known, target: str = "demand") -> np.ndarray:
    """Same time, average of the last seven complete days."""
    return np.mean([same_slots(known.history[target], known.day, back) for back in range(2, 9)], axis=0)


def last_known_day(known: Known, target: str = "demand") -> np.ndarray:
    """Same time, two days before: the last complete day at 9:00."""
    return same_slots(known.history[target], known.day, 2)


SOLAR_RULES = {"last_known_day": last_known_day, "average_of_last_week": average_of_last_week}
RULES = {"last_week": last_week, "last_similar_day": last_similar_day}
