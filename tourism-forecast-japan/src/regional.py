"""Split the national forecast between the 47 prefectures.

nights in a prefecture = visitors to Japan x nights per visitor in this prefecture

The nights per visitor are measured on the same month of the last known years,
because the seasons differ: Hokkaido is busy in winter, Kyoto in spring.

Wide tables have one row per month and one column per (country, prefecture).
"""

import pandas as pd

from collect_stays import TOTAL
from config import STAYS_FILE
from features import hide_covid

OLD_SURVEY = "to 2025"  # the survey changed in 2026: the levels cannot be compared


def load_nights(survey: str = OLD_SURVEY) -> pd.DataFrame:
    """Nights by month, country and prefecture."""
    nights = pd.read_csv(STAYS_FILE, parse_dates=["date"])
    nights = nights[(nights["survey"] == survey) & (nights["prefecture"] != TOTAL)]
    return nights.pivot(index="date", columns=["country", "prefecture"], values="nights").sort_index().astype(float)


def nights_per_visitor(
    nights: pd.DataFrame, arrivals: pd.DataFrame, last_month: pd.Timestamp, years: int
) -> pd.DataFrame:
    """Nights per visitor for each calendar month (1 to 12).

    Uses the last `years` known values of each month, up to `last_month`.
    The COVID months are never used.
    """
    known = hide_covid(nights.loc[:last_month]).dropna()
    visitors = arrivals.loc[known.index]
    recent = known.groupby(known.index.month).tail(years).index
    month = recent.month
    visitors = visitors.loc[recent].groupby(month).sum()
    ratios = known.loc[recent].groupby(month).sum()
    for country in ratios.columns.unique("country"):
        ratios[country] = ratios[country].div(visitors[country], axis=0).to_numpy()
    return ratios


def split_by_prefecture(arrivals_forecast: pd.DataFrame, ratios: pd.DataFrame) -> pd.DataFrame:
    """Turn a forecast of arrivals by country into nights by prefecture."""
    nights = ratios.loc[arrivals_forecast.index.month].set_axis(arrivals_forecast.index)
    for country in nights.columns.unique("country"):
        nights[country] = nights[country].mul(arrivals_forecast[country], axis=0).to_numpy()
    return nights


def sum_countries(nights: pd.DataFrame, groups: dict[str, list[str]]) -> pd.DataFrame:
    """Add up the countries of each group, prefecture by prefecture."""
    return pd.concat(
        {name: sum(nights[country] for country in members) for name, members in groups.items()},
        axis=1,
        names=["group", "prefecture"],
    )


def repeat_last_year(nights: pd.DataFrame, dates: pd.DatetimeIndex, last_month: pd.Timestamp) -> pd.DataFrame:
    """Reference to beat: the last known nights of the same month, without any model."""
    ones = pd.DataFrame(1.0, index=nights.index.union(dates), columns=nights.columns.unique("country"))
    return split_by_prefecture(ones.loc[dates], nights_per_visitor(nights, ones, last_month, years=1))


def compare_with_reality(forecast: pd.DataFrame, actual: pd.DataFrame) -> pd.DataFrame:
    """Long table: group, prefecture, date, forecast, actual."""
    columns = {"forecast": forecast.unstack(), "actual": actual[forecast.columns].unstack()}
    table = pd.DataFrame(columns).rename_axis(["group", "prefecture", "date"]).reset_index()
    if table.isna().any().any():
        raise ValueError("Missing forecast or actual value")
    return table


def weighted_error(table: pd.DataFrame, by: str | list[str]) -> pd.Series:
    """Sum of the errors in % of the actual nights (WAPE).

    A plain average of percentages would give the same weight to Tottori and
    to Tokyo, and explode on prefectures with a handful of visitors.
    """
    error = (table["forecast"] - table["actual"]).abs()
    keys = [table[name] for name in ([by] if isinstance(by, str) else by)]
    return 100 * error.groupby(keys, sort=False).sum() / table["actual"].groupby(keys, sort=False).sum()


def misplaced_share(forecast: pd.Series, actual: pd.Series) -> float:
    """Share of the nights (%) put in the wrong prefecture, whatever the total."""
    return 50 * (forecast / forecast.sum() - actual / actual.sum()).abs().sum()


def sort_by_size(nights: pd.DataFrame) -> pd.Series:
    """Size of each prefecture in each group: "large" from 2% of the nights, "medium" from 0.5%."""
    total = nights.sum()
    share = 100 * total / total.groupby(level="group").transform("sum")
    return pd.cut(share, [-1, 0.5, 2, 100], right=False, labels=["small", "medium", "large"]).astype(str).rename("size")
