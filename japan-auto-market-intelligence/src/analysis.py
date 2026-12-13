"""Calculations shared by the notebooks."""

import numpy as np
import pandas as pd
from statsmodels.tsa.seasonal import STL

from config import BREAKS_FILE, JAPAN, MAKERS, POWERTRAIN_FILE, PRODUCTION_REGIONS, VOLUMES_FILE


def load_volumes() -> pd.DataFrame:
    """Monthly volumes of the three carmakers (public data)."""
    return pd.read_csv(VOLUMES_FILE, parse_dates=["month", "edition"])


def load_powertrain() -> pd.DataFrame:
    """Registrations by powertrain in Japan (JADA, local file only)."""
    if not POWERTRAIN_FILE.exists():
        raise FileNotFoundError("JADA data is not in Git: run python src/update.py first.")
    return pd.read_csv(POWERTRAIN_FILE, parse_dates=["month", "edition"])


def load_breaks() -> pd.DataFrame:
    """Known events and changes of method."""
    return pd.read_csv(BREAKS_FILE, parse_dates=["start", "end"])


def market_shocks(breaks: pd.DataFrame) -> pd.DataFrame:
    """Events that disturbed every carmaker, indicator and region."""
    return breaks[(breaks[["maker", "indicator", "region"]].isin(["All", "all"])).all(axis=1)]


def monthly(volumes: pd.DataFrame, indicator: str, by: str | list[str], region: str | None = None) -> pd.DataFrame:
    """One row per month, one column per maker, region..."""
    table = volumes[volumes["indicator"] == indicator]
    if region:
        table = table[table["region"] == region]
    wide = table.pivot_table(index="month", columns=by, values="units", aggfunc="sum")
    if by == "maker":
        wide = wide[[maker for maker in MAKERS if maker in wide]]
    return wide.asfreq("MS")


def rolling_year(table: pd.DataFrame) -> pd.DataFrame:
    """Total of the last 12 months: shows the trend without the seasons."""
    return table.rolling(12).sum().dropna(how="all")


def compare_periods(volumes: pd.DataFrame, before: slice, after: slice) -> pd.DataFrame:
    """Production by maker and region over two periods, with the change."""
    table = monthly(volumes, "production", ["maker", "region"])
    for period in (before, after):
        if len(table.loc[period]) != 12:
            raise ValueError("Each period must have 12 months.")
    result = pd.DataFrame({"before": table.loc[before].sum(), "after": table.loc[after].sum()}).astype(int)
    result["change"] = result["after"] - result["before"]
    # A region without production has no meaningful change in %.
    result["change_pct"] = 100 * result["change"] / result["before"].replace(0, np.nan)
    return result.reindex(pd.MultiIndex.from_product([MAKERS, PRODUCTION_REGIONS], names=["maker", "region"]))


def seasonal_index(table: pd.DataFrame, years: range) -> pd.DataFrame:
    """Month divided by the average month of its year (100 = average)."""
    table = table[table.index.year.isin(list(years))]
    index = 100 * table / table.groupby(table.index.year).transform("mean")
    return index.set_index([index.index.year.rename("year"), index.index.month.rename("month_number")])


def seasonal_strength(series: pd.Series) -> float:
    """Between 0 (no season) and 1 (the same shape every year).

    Method of Hyndman and Athanasopoulos, "Forecasting: Principles and
    Practice", on the logarithm of the series. With few years, it is optimistic.
    """
    if (series <= 0).any():
        return np.nan
    parts = STL(np.log(series), period=12, robust=True).fit()
    return max(0.0, 1 - parts.resid.var() / (parts.resid + parts.seasonal).var())


def export_share(volumes: pd.DataFrame) -> pd.DataFrame:
    """Exports as % of production in Japan, over the last 12 months."""
    built = rolling_year(monthly(volumes, "production", "maker", JAPAN))
    return 100 * rolling_year(monthly(volumes, "exports", "maker")) / built


def forecast_series(volumes: pd.DataFrame) -> pd.DataFrame:
    """Series to forecast: production by maker and region, and sales in Japan.

    Honda no longer builds cars in Europe: this series is left out.
    """
    production = monthly(volumes, "production", ["maker", "region"])
    production = production.loc[:, production.iloc[-12:].min() > 0]
    production.columns = [f"{maker} | production | {region}" for maker, region in production]
    sales = monthly(volumes, "sales", "maker").add_suffix(" | sales | Japan")
    order = {maker: number for number, maker in enumerate(MAKERS)}
    both = pd.concat([production, sales], axis=1).astype(float)
    return both[sorted(both, key=lambda name: (name.split(" | ")[1], order[name.split(" | ")[0]]))]
