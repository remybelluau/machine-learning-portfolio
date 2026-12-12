"""Second page: how the origins of visitors to Japan change."""

import streamlit as st

import data
import facts
import plots
from config import FORECAST_GROUPS

CHART = {"displayModeBar": False}


def show() -> None:
    with st.container(key="hero"):
        st.title("Where visitors come from")
    history = facts.load_arrivals()
    regions = facts.load_arrivals("region")
    total = data.sum_by_year(facts.load_arrivals("total"))["All countries"]
    # "Other ..." columns are sums of small countries, and groups are not origins.
    names = [name for name in history if name not in FORECAST_GROUPS and not name.startswith("Other")]
    share = 100 * data.sum_by_year(history[names]).div(total, axis=0)

    with st.container(key="board_change"):
        st.subheader("Which origins gain or lose weight?")
        left, middle, right = st.columns(3)
        years = list(share.index)
        before = left.selectbox("Compare", years[:-1], index=years.index(2019), filter_mode=None)
        later = [year for year in years if year > before]
        after = middle.selectbox("With", later, index=len(later) - 1, filter_mode=None)
        count = right.slider("Number of origins", 5, 20, 12)
        st.plotly_chart(plots.plot_origin_change(share, before, after, count), key="origin_chart", config=CHART)
        if {before, after} & {2020, 2021, 2022}:
            st.warning("Borders were closed or partly closed from 2020 to 2022: these shares are not typical.")

    with st.container(key="board_continent"):
        st.subheader("Share of each continent")
        region_share = 100 * data.sum_by_year(regions).div(total, axis=0)
        st.plotly_chart(plots.plot_region_share(region_share), key="region_chart", config=CHART)

    with st.container(key="board_season"):
        st.subheader("When do they come?")
        choice = st.selectbox("Origin", [*FORECAST_GROUPS, *sorted(names)], filter_mode=None)
        st.caption("100 = average month of the year. Red: busier. Blue: quieter. 2020 to 2022 is hidden.")
        index = data.compute_seasonal_index(history[[choice]])[choice]
        st.plotly_chart(plots.plot_seasonality(index), key="season_chart", config=CHART)
