"""Streamlit app: forecast and origins of visitors to Japan.

Run from the project folder: streamlit run app/streamlit_app.py

The app only reads the files of data/processed. The forecast itself is
computed beforehand by src/make_forecast.py.
"""

import sys
from pathlib import Path

import pandas as pd
import streamlit as st

sys.path.append(str(Path(__file__).resolve().parents[1] / "src"))

import data
import plots
from config import FORECAST_FILE, FORECAST_GROUPS, GROUP_COLORS, SCORES_FILE

GROUP_HELP = {
    "French-speaking": "France",
    "English-speaking": "United States, United Kingdom, Australia",
    "Canada (bilingual)": "Canada, kept apart because it is bilingual",
}
SOURCES = (
    "Sources: Japan National Tourism Organization (JNTO), visitor arrivals by nationality; "
    "calendar variables from the French Ministry of Education, NSW Department of Education and Ontario Regulation 304. "
    "JNTO counts nationalities, not languages."
)

# The toolbar of Plotly hides the legend on a phone.
CHART_CONFIG = {"displayModeBar": False}

st.set_page_config(page_title="Visitors to Japan: forecast", page_icon=":material/travel:", layout="wide")


@st.cache_data
def load_history() -> tuple[pd.DataFrame, pd.DataFrame, pd.Series]:
    """Monthly arrivals: countries with the groups added, regions, total."""
    countries = data.load_arrivals("country")
    groups = data.sum_groups(countries, FORECAST_GROUPS)
    return pd.concat([groups, countries], axis=1), data.load_arrivals("region"), data.load_arrivals("total")["All countries"]


@st.cache_data
def load_forecast() -> tuple[pd.DataFrame, pd.DataFrame]:
    return pd.read_csv(FORECAST_FILE, parse_dates=["date", "origin"]), pd.read_csv(SCORES_FILE)


def get_color(series: str) -> str:
    """A country wears the colour of its group."""
    for group, members in FORECAST_GROUPS.items():
        if series == group or series in members:
            return GROUP_COLORS[group]
    return plots.BLUE


def show_forecast(history: pd.DataFrame, forecasts: pd.DataFrame, scores: pd.DataFrame, ink: str) -> None:
    left, right = st.columns([2, 1])
    # France and Canada are already there as groups.
    single = [name for members in FORECAST_GROUPS.values() if len(members) > 1 for name in members]
    series = left.selectbox("Group or country", [*FORECAST_GROUPS, *single])
    start_year = right.select_slider("Show history from", options=list(range(2003, 2026)), value=2023)
    if series in GROUP_HELP:
        st.caption(GROUP_HELP[series])

    rows = forecasts[forecasts["series"] == series]
    expected, last_year = rows["forecast"].sum(), rows["naive"].sum()
    peak = rows.loc[rows["forecast"].idxmax()]
    errors = scores[scores["series"] == series].set_index(["model", "set"])["mape"]
    own_scores, naive_error = errors["LightGBM"], errors["Same month last year", "final test"]

    first, second, third = st.columns(3)
    first.metric("Next 12 months", f"{expected:,.0f}", f"{100 * (expected / last_year - 1):+.1f}% vs last 12 months")
    second.metric("Busiest month", f"{peak['date']:%B %Y}", f"{peak['forecast']:,.0f} arrivals", delta_color="off", delta_arrow="off")
    third.metric(
        "Typical error of a month", f"± {own_scores['final test']:.0f}%",
        "measured on the last 12 months", delta_color="off", delta_arrow="off",
    )

    st.plotly_chart(
        plots.plot_forecast(history.loc[f"{start_year}":, series].dropna(), rows, get_color(series), ink),
        key="forecast_chart", config=CHART_CONFIG,
    )
    st.info(
        f"How to read it: the interval held 80% of past months. Over the last 12 months, the average error was "
        f"{own_scores['final test']:.1f}% for this model and {naive_error:.1f}% when simply repeating last year "
        "(dotted line). A small difference between the two lines is not a signal.",
        icon=":material/info:",
    )
    with st.expander("Forecast table"):
        table = rows[["date", "forecast", "low", "high", "naive"]].assign(date=rows["date"].dt.strftime("%B %Y"))
        table.columns = ["Month", "Forecast", "Low (80%)", "High (80%)", "Same month last year"]
        st.dataframe(table.style.format(thousands=",", precision=0), hide_index=True)
        st.download_button(
            "Download (CSV)", rows.to_csv(index=False), f"forecast_{series.split()[0].lower()}.csv", "text/csv"
        )


def show_origins(history: pd.DataFrame, regions: pd.DataFrame, total: pd.Series, ink: str) -> None:
    yearly_total = data.sum_by_year(total.to_frame())["All countries"]
    # "Other ..." columns are sums of small countries, and groups are not origins.
    names = [name for name in history if name not in FORECAST_GROUPS and not name.startswith("Other")]
    share = 100 * data.sum_by_year(history[names]).div(yearly_total, axis=0)

    st.subheader("Which origins gain or lose weight?")
    left, middle, right = st.columns(3)
    years = list(share.index)
    before = left.selectbox("Compare", years[:-1], index=years.index(2019))
    later = [year for year in years if year > before]
    after = middle.selectbox("With", later, index=len(later) - 1)
    count = right.slider("Number of origins", 5, 20, 12)
    st.plotly_chart(plots.plot_origin_change(share, before, after, count, ink), key="origin_chart", config=CHART_CONFIG)
    if {before, after} & {2020, 2021, 2022}:
        st.warning("Borders were closed or partly closed from 2020 to 2022: these shares are not typical.")

    st.subheader("Share of each continent")
    region_share = 100 * data.sum_by_year(regions).div(yearly_total, axis=0)
    st.plotly_chart(plots.plot_region_share(region_share), key="region_chart", config=CHART_CONFIG)

    st.subheader("When do they come?")
    choice = st.selectbox("Origin", [*FORECAST_GROUPS, *sorted(names)])
    st.caption("100 = average month of the year. Red: busier. Blue: quieter. 2020-2022 is hidden.")
    index = data.compute_seasonal_index(history[[choice]])[choice]
    st.plotly_chart(plots.plot_seasonality(index), key="season_chart", config=CHART_CONFIG)


def show_model(scores: pd.DataFrame) -> None:
    st.subheader("How good is the forecast?")
    st.markdown(
        "Average error of a monthly forecast (MAPE), over the three groups. Validation: 9 past dates. "
        "Final test: November 2025 to October 2026, kept aside and used once."
    )
    groups = scores[scores["series"].isin(list(FORECAST_GROUPS))]
    table = groups.groupby(["model", "set"], sort=False)["mape"].mean().unstack()
    table.columns = [name.capitalize() for name in table.columns]
    st.dataframe(table.rename_axis("Model").style.format("{:.1f}%"))
    st.markdown(
        """
**SARIMA was chosen first, and failed.** It was the best in validation, but growth slowed down sharply in 2026 and it
kept extending the old trend.

**LightGBM is used here instead** because its error is stable (about 9% in both cases). This choice was made *after*
seeing the final test, so its test score is not a proof. On that year it is only level with "same month last year".
The real check will be the next months published by JNTO.

**What was tested**
- Weather in Tokyo: no gain, even when known in advance.
- Exchange rate: a gain limited to the post-COVID recovery, not proven.
- Easter: a small gain in March and April, none for France.

**What the model cannot foresee:** an earthquake, a pandemic, a new visa rule, a sudden change of trend.
"""
    )


history, regions, total = load_history()
forecasts, scores = load_forecast()
ink = "#efefef" if st.context.theme.type == "dark" else "#191919"

st.title("Who will visit Japan?")
st.markdown(
    f"Monthly arrivals of French-speaking and English-speaking visitors: 12-month forecast from "
    f"{forecasts['origin'].iloc[0]:%B %Y}, and how the origins of visitors change."
)
forecast_tab, origins_tab, model_tab = st.tabs(["Forecast", "Origins", "Model"])
with forecast_tab:
    show_forecast(history, forecasts, scores, ink)
with origins_tab:
    show_origins(history, regions, total, ink)
with model_tab:
    show_model(scores)
st.caption(SOURCES + " September and October 2026 are estimates.")
