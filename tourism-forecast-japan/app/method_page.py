"""Third page: method, tests and limits."""

import streamlit as st

import facts
from config import FORECAST_GROUPS

CODE_URL = "https://github.com/remybelluau/machine-learning-portfolio"


def show() -> None:
    with st.container(key="hero"):
        st.title("How it works")
    with st.container(key="board_method"):
        st.subheader("From past arrivals to a plan")
        st.markdown(
            f"""
1. **The question.** For each country and each of the next 12 months: how much will arrivals grow compared with the same
   month one year before?
2. **The clues.** Past arrivals since 2003, recent growth, month, Easter, public and school holidays. The months of closed
   borders (2020 to 2022) are hidden.
3. **The model.** LightGBM: 300 small decision trees, each one correcting the errors of the previous ones.
   It learns from 15 distant countries, because the five shown here give few examples.
4. **The regions.** The national forecast is split between the 47 prefectures with the nights per visitor of each month.
5. **The plan.** Simple rules on these numbers. No machine learning there: you can check every sentence on the page.

The code and the notebooks are on [GitHub]({CODE_URL}).
"""
        )
    with st.container(key="board_scores"):
        st.subheader("Models compared")
        st.markdown(
            "Average error of one month (MAPE), over the three groups. **Validation:** 9 past dates, 12 months forecast each "
            "time. **Final test:** November 2025 to October 2026, not used for training."
        )
        scores = facts.load_scores()
        groups = scores[scores["series"].isin(list(FORECAST_GROUPS))]
        table = groups.groupby(["model", "set"], sort=False)["mape"].mean().unstack()
        table.columns = [name.capitalize() for name in table.columns]
        st.dataframe(table.rename_axis("Model").style.format("{:.1f}%"))
        st.markdown(
            """
**SARIMA was chosen first, and failed.** It was the best in validation, but growth slowed down sharply in 2026 and it kept
extending the old trend. LightGBM replaced it *after* this result, so its test score is not a neutral proof. On that year
it is only level with "same month last year". The next months published by JNTO will be the real check.

**No data leak was found.** Replacing every figure after the forecast date by absurd values changes nothing in the forecasts.
"""
        )
    with st.container(key="board_limits"):
        st.subheader("Tested, and limits")
        st.markdown(
            """
**Tested without a proven gain:** weather in Tokyo (even when known in advance), scheduled flights to Japan, long weekends and
Japanese holidays. The exchange rate helped in 2024 but not since, and it made the likely range too narrow: it was left out.

**What it cannot foresee:** an earthquake, a pandemic, a new visa rule, a sudden change of trend.

**Weak points of the data**
- Regions: the survey changed in January 2026, so the split relies on 2025. It was checked on January to September 2026:
  3 to 4% of the nights were placed in the wrong prefecture.
- Ages: the Tokyo survey is not weighted, and few French visitors aged 45 or more answered.
- Spending: average of 2023 to 2025, because one year alone is unstable for small items such as tours.
"""
        )
