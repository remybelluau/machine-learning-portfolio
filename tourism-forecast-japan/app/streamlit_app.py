"""Inbound Line: when foreign visitors come to Japan, where they go, what they spend.

Run from the project folder: streamlit run app/streamlit_app.py

The app only reads the files of data/processed. The forecasts are computed
beforehand by src/make_forecast.py and src/make_regional_forecast.py.
"""

import sys
from pathlib import Path

import streamlit as st

APP_DIR = Path(__file__).resolve().parent
PROJECT_DIR = APP_DIR.parent
if str(PROJECT_DIR / "src") not in sys.path:
    sys.path.append(str(PROJECT_DIR / "src"))


def forget_old_version() -> None:
    """Drop the modules and data kept in memory when the files have changed.

    Streamlit Community Cloud updates the files without restarting Python: the
    new pages would run with the old modules, and the app would crash.
    """
    code = [*APP_DIR.glob("*.py"), *(PROJECT_DIR / "src").glob("*.py")]
    files = [*code, *(PROJECT_DIR / "data" / "processed").glob("*.csv")]
    version = max(file.stat().st_mtime_ns for file in files)
    if getattr(sys, "inbound_line_version", None) != version:
        for file in code:
            sys.modules.pop(file.stem, None)
        st.cache_data.clear()
        sys.inbound_line_version = version


forget_old_version()

import facts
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

months = [f"{month:%B %Y}" for month in facts.load_estimates()]
estimates = f"; {signage.join_words(months)} {'are estimates' if len(months) > 1 else 'is an estimate'}" if months else ""
st.caption(
    f"Sources: Japan National Tourism Organization (arrivals by nationality{estimates}), "
    "Japan Tourism Agency (accommodation survey, inbound consumption survey), Tokyo Metropolitan Government "
    "(visitor survey). Figures were processed for this project. French-speaking = France. English-speaking = "
    "United States, United Kingdom, Australia. These are nationalities, not languages."
)
