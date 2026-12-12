"""Load the clean visitor table and compute the indicators of the analysis."""

import pandas as pd

from config import JNTO_CLEAN_FILE


def load_arrivals(level: str = "country") -> pd.DataFrame:
    """Return one row per month and one column per name ("country", "region" or "total")."""
    df = pd.read_csv(JNTO_CLEAN_FILE, parse_dates=["date"])
    df = df[df["level"] == level]
    return df.pivot(index="date", columns="name", values="arrivals").asfreq("MS")


def sum_groups(countries: pd.DataFrame, groups: dict[str, list[str]]) -> pd.DataFrame:
    """Add up countries by group. A month is empty if one country is missing."""
    return pd.DataFrame(
        {name: countries[members].sum(axis=1, min_count=len(members)) for name, members in groups.items()}
    )


def sum_by_year(monthly: pd.DataFrame) -> pd.DataFrame:
    """Add up the months by year, keeping only years with 12 months."""
    by_year = monthly.groupby(monthly.index.year)
    yearly = by_year.sum().where(by_year.count() == 12).dropna(how="all")
    return yearly.rename_axis("year")


def compute_seasonal_index(monthly: pd.DataFrame) -> pd.DataFrame:
    """Express each month as a percentage of the average month of its year."""
    yearly_mean = sum_by_year(monthly) / 12
    return 100 * monthly / yearly_mean.reindex(monthly.index.year).set_axis(monthly.index)


def compare_to_2019(monthly: pd.DataFrame) -> pd.DataFrame:
    """Express each month since 2020 as a percentage of the same month of 2019."""
    reference = monthly.loc["2019"]
    reference.index = reference.index.month
    recent = monthly.loc["2020":]
    return 100 * recent / reference.reindex(recent.index.month).set_axis(recent.index)
