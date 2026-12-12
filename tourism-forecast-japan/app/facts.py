"""Numbers shown by the planner page, computed from the files of data/processed."""

import pandas as pd
import streamlit as st

import data
import forecast_log
from config import (
    ACTIVITIES_FILE,
    CHECK_FILE,
    FORECAST_FILE,
    FORECAST_GROUPS,
    JNTO_CLEAN_FILE,
    REGIONAL_FORECAST_FILE,
    REGIONAL_SCORES_FILE,
    SCORES_FILE,
    SPENDING_FILE,
    STAYS_FILE,
    TOKYO_SURVEY_FILE,
)

ALL = "All countries"
RECENT_YEARS = [2023, 2024, 2025]  # since the reopening
LAST_FULL_YEAR = 2025  # the accommodation survey changed in January 2026
AGES = ["15-29", "30-44", "45+"]


@st.cache_data
def load_arrivals(level: str = "country") -> pd.DataFrame:
    """Monthly arrivals; the groups are added next to the countries."""
    arrivals = data.load_arrivals(level)
    if level != "country":
        return arrivals
    return pd.concat([data.sum_groups(arrivals, FORECAST_GROUPS), arrivals], axis=1)


@st.cache_data
def load_forecast(series: str) -> pd.DataFrame:
    """Next 12 months: forecast, interval, same month last year."""
    table = pd.read_csv(FORECAST_FILE, parse_dates=["date"])
    return table[table["series"] == series].set_index("date")


@st.cache_data
def load_check(series: str) -> pd.DataFrame:
    """Final test: forecast made a year ago, next to reality."""
    table = pd.read_csv(CHECK_FILE, parse_dates=["date"])
    return table[table["series"] == series].set_index("date")


@st.cache_data
def load_log(series: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Every published forecast, and those whose month is known today."""
    log = forecast_log.load_log()
    log = log[log["series"] == series]
    return log, forecast_log.check_log(log, load_arrivals())


@st.cache_data
def load_estimates() -> list[pd.Timestamp]:
    """Months that JNTO still marks as estimates."""
    table = pd.read_csv(JNTO_CLEAN_FILE, parse_dates=["date"])
    return sorted(table.loc[table["is_estimate"], "date"].unique())


@st.cache_data
def load_scores() -> pd.DataFrame:
    return pd.read_csv(SCORES_FILE)


@st.cache_data
def load_regions(group: str) -> pd.DataFrame:
    """Forecast of the nights, one row per month and prefecture."""
    table = pd.read_csv(REGIONAL_FORECAST_FILE, parse_dates=["date"])
    return table[table["group"] == group]


@st.cache_data
def load_real_nights(group: str) -> pd.DataFrame:
    """Published nights of the last comparable year: one row per month, one column per prefecture."""
    table = pd.read_csv(STAYS_FILE, parse_dates=["date"])
    table = table[(table["date"].dt.year == LAST_FULL_YEAR) & table["country"].isin(FORECAST_GROUPS[group])]
    return table.groupby([table["date"].dt.month, "prefecture"])["nights"].sum(min_count=len(FORECAST_GROUPS[group])).unstack()


@st.cache_data
def load_regional_error(group: str) -> float:
    """Average past error (%) of one month in a large prefecture."""
    scores = pd.read_csv(REGIONAL_SCORES_FILE)
    rows = scores[(scores["group"] == group) & (scores["size"] == "large") & scores["method"].str.contains("split")]
    return rows["wape"].item()


@st.cache_data
def load_tokyo(group: str, topic: str) -> tuple[pd.DataFrame, pd.Series]:
    """Share (%) of visitors by area or activity and age, and number of answers by age."""
    survey = pd.read_csv(TOKYO_SURVEY_FILE)
    rows = survey[
        survey["country"].isin(FORECAST_GROUPS[group])
        & (survey["topic"] == topic)
        & survey["year"].isin(RECENT_YEARS)
        & survey["age"].isin(AGES)
    ]
    counts = rows.groupby(["item", "age"])[["yes", "answers"]].sum()
    total = rows.groupby("item")[["yes", "answers"]].sum()
    share = (100 * counts["yes"] / counts["answers"]).unstack()[AGES]
    share["all"] = 100 * total["yes"] / total["answers"]
    return share.sort_values("all", ascending=False), counts["answers"].unstack()[AGES].max()


def _average_by_arrivals(table: pd.DataFrame, group: str, keys: list[str]) -> pd.DataFrame:
    """Average of the countries of a group: a country counts as much as its visitors."""
    members = FORECAST_GROUPS[group]
    yearly = data.sum_by_year(load_arrivals()[members])
    rows = table[table["country"].isin(members)]
    weight = pd.Series([yearly.loc[y, c] for y, c in zip(rows["year"], rows["country"])], index=rows.index)
    values = rows.drop(columns=[*keys, "country"]).select_dtypes("number")
    by = [rows[key] for key in keys]
    return values.mul(weight, axis=0).groupby(by).sum().div(weight.groupby(by).sum(), axis=0)


@st.cache_data
def load_spending(group: str) -> pd.DataFrame:
    """Yen per visitor and trip, average of the recent years: this group and all visitors.

    One single year is too noisy: for tours, the figure of a country can double.
    """
    table = pd.read_csv(SPENDING_FILE)
    table = table[table["year"].isin(RECENT_YEARS)]
    own = _average_by_arrivals(table, group, ["year", "item"])["yen_per_visitor"].groupby("item").mean()
    everyone = table[table["country"] == ALL].groupby("item")["yen_per_visitor"].mean()
    return pd.DataFrame({"group": own, "all": everyone})


@st.cache_data
def load_wishes(group: str) -> pd.DataFrame:
    """Latest survey: share (%) who did each activity, share who want it next time."""
    table = pd.read_csv(ACTIVITIES_FILE)
    table = table[table["year"] == table["year"].max()].drop(columns="answers")
    wishes = _average_by_arrivals(table, group, ["year", "activity"]).droplevel("year")
    wishes["gap"] = wishes["wants_next"] - wishes["did"]
    return wishes.sort_values("gap", ascending=False)
