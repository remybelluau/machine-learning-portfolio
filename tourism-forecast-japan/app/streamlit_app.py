"""Inbound Line: when foreign visitors come to Japan, where they go, what they spend.

Run from the project folder: streamlit run app/streamlit_app.py

The app only reads the files of data/processed. The forecasts are computed
beforehand by src/make_forecast.py and src/make_regional_forecast.py.
"""

import sys
from pathlib import Path

import streamlit as st

sys.path.append(str(Path(__file__).resolve().parents[1] / "src"))

import method_page
import origins_page
import planner_page
import signage

st.set_page_config(page_title="Inbound Line: visitors to Japan", page_icon=":material/train:", layout="wide")
st.html(f"<style>{signage.CSS}</style>")

pages = [
    st.Page(planner_page.show, title="Plan my year", url_path="plan", default=True),
    st.Page(origins_page.show, title="Where visitors come from", url_path="origins"),
    st.Page(method_page.show, title="How it works", url_path="method"),
]
st.navigation(pages, position="top").run()

st.caption(
    "Sources: Japan National Tourism Organization (arrivals by nationality; September and October 2026 are estimates), "
    "Japan Tourism Agency (accommodation survey, inbound consumption survey), Tokyo Metropolitan Government "
    "(visitor survey). Figures were processed for this project. French-speaking = France. English-speaking = "
    "United States, United Kingdom, Australia. These are nationalities, not languages."
)
