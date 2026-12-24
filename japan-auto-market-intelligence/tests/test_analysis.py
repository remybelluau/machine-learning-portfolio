"""The calculations of the notebooks, on small examples with a known answer."""

import numpy as np
import pandas as pd
import pytest

import analysis
from config import MAKERS

MONTHS = pd.date_range("2019-01-01", periods=48, freq="MS")


def test_rolling_year_needs_twelve_months():
    table = pd.DataFrame({"Toyota": 1.0}, index=MONTHS[:13])
    assert analysis.rolling_year(table)["Toyota"].tolist() == [12, 12]


def test_seasonal_index_averages_100_each_year():
    table = pd.DataFrame({"Toyota": np.arange(1.0, 49.0)}, index=MONTHS)
    index = analysis.seasonal_index(table, range(2020, 2022))
    assert index.groupby("year")["Toyota"].mean().tolist() == pytest.approx([100, 100])
    assert index.index.get_level_values("year").unique().tolist() == [2020, 2021]


def test_seasonal_strength_separates_season_and_noise():
    noise = np.random.default_rng(0).normal(0, 0.05, 48)
    season = np.tile(np.sin(np.arange(12)), 4)
    assert analysis.seasonal_strength(pd.Series(1000 * np.exp(season + noise), MONTHS)) > 0.9
    assert analysis.seasonal_strength(pd.Series(1000 * np.exp(noise), MONTHS)) < 0.7
    assert np.isnan(analysis.seasonal_strength(pd.Series(0.0, MONTHS)))


def test_compare_periods():
    volumes = analysis.load_volumes()
    result = analysis.compare_periods(volumes, slice("2019-01", "2019-12"), slice("2024-01", "2024-12"))
    totals = result.groupby("maker")[["before", "after"]].sum().loc[MAKERS]
    assert totals.loc["Toyota"].tolist() == [9_053_517, 9_521_876]
    with pytest.raises(ValueError):
        analysis.compare_periods(volumes, slice("2019-01", "2019-06"), slice("2024-01", "2024-12"))


def test_export_share():
    share = analysis.export_share(analysis.load_volumes())
    assert share.loc["2025-12-01", "Nissan"] == pytest.approx(58.3, abs=0.05)
