"""Rolling validation: each month is forecast by a model trained only on the days known when that month starts."""
import pandas as pd

from score_rules import FIRST, LAST

DAY = pd.Timedelta(days=1)


def folds(first: str = FIRST, last: str = LAST):
    """(last training day, first day scored, last day scored) for each month."""
    for month in pd.period_range(first, last, freq="M"):
        start = month.start_time
        # The model is trained at 9:00 the day before `start`. That day is not finished: training stops the day before it.
        yield start - 2 * DAY, start, month.end_time.normalize()


def forecast_month(make_model, x: pd.DataFrame, y: pd.Series, fold) -> pd.Series:
    last_training_day, start, end = fold
    past = x.index < last_training_day + DAY
    month = (x.index >= start) & (x.index < end + DAY)
    return make_model().fit(x[past], y[past]).predict(x[month])


def rolling_forecast(make_model, x: pd.DataFrame, y: pd.Series, months=None) -> pd.Series:
    return pd.concat([forecast_month(make_model, x, y, fold) for fold in (months or folds())])
