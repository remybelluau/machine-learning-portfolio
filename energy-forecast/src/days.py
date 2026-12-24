"""Working days and days off, as they matter for electricity demand."""
import jpholiday
import pandas as pd

# Days when many companies close although they are not public holidays. Dates chosen by hand:
# the usual New Year break and the core of Obon. Companies differ.
NEW_YEAR = {(12, 29), (12, 30), (12, 31), (1, 1), (1, 2), (1, 3)}
OBON = {(8, 13), (8, 14), (8, 15), (8, 16)}


def is_off(day: pd.Timestamp) -> bool:
    """Weekend, public holiday, New Year break or Obon."""
    return bool(day.day_of_week >= 5 or jpholiday.is_holiday(day.date()) or (day.month, day.day) in NEW_YEAR | OBON)
