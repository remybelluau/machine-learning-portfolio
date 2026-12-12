"""Main page: when they come, where they go, who they are, what they spend."""

import pandas as pd
import streamlit as st

import facts
import plots
import signage as sg
from config import GROUP_COLORS

# Group -> name in a sentence.
PEOPLE = {
    "French-speaking": "French-speaking visitors",
    "English-speaking": "English-speaking visitors",
    "Canada (bilingual)": "Canadian visitors",
}
# Business -> pictogram, what it sells in the spending survey, sections of the page
# (the most useful first), advice, activities it could offer.
BUSINESSES = {
    "Guided tours": {
        "icon": "tour",
        "title": "For your guided tours",
        "sections": ["who", "wishes", "where", "spending"],
        "item": "Tours and guides",
        "busy": "Book your guides early",
        "quiet": "test small-group or themed tours",
        "ideas": [
            "Nature tours, rural stays", "Seasons (blossoms, autumn leaves, snow)", "Watching sports (sumo, football)",
            "History and traditional culture", "Everyday life in Japan", "Pop culture", "Film and anime locations",
        ],
    },
    "Hotel": {
        "icon": "hotel",
        "title": "For your hotel",
        "sections": ["where", "spending", "wishes", "who"],
        "item": "Accommodation",
        "busy": "Open all your rooms and review your prices",
        "quiet": "offer longer stays at a lower price",
        "ideas": ["Stay in a ryokan", "Hot springs"],
    },
    "Restaurant": {
        "icon": "restaurant",
        "title": "For your restaurant",
        "sections": ["spending", "who", "where", "wishes"],
        "item": "Food and drink",
        "busy": "Plan more staff and a menu in their language",
        "quiet": "count on residents instead",
        "ideas": ["Japanese food", "Sake and shochu"],
    },
    "Travel agency": {
        "icon": "luggage",
        "title": "For your travel agency",
        "sections": ["where", "wishes", "spending", "who"],
        "item": "Whole trip",
        "busy": "Reserve rooms and trains early",
        "quiet": "sell off-season packages",
        "ideas": [
            "Nature tours, rural stays", "Seasons (blossoms, autumn leaves, snow)", "Hot springs", "Stay in a ryokan",
            "Ski and snowboard", "Watching sports (sumo, football)", "Theatre and concerts",
        ],
    },
}
CLASSIC_ROUTE = ["Tokyo", "Kyoto", "Osaka"]
BUSY, QUIET = 1.15, 0.75  # compared with an average month
MIN_ANSWERS = 100
CHART = {"displayModeBar": False}
SHORT_AREAS = {
    "Around Tokyo Station/Marunouchi/Nihonbashi": "Tokyo Station/Marunouchi",
    "Harajuku/Omotesando/Aoyama": "Harajuku/Omotesando",
}

# The map is drawn in Python; this script only reports which square was clicked.
CLICKABLE_MAP = st.components.v2.component(
    "prefecture_map",
    html="<div></div>",
    js="""
export default function({ data, parentElement, setTriggerValue }) {
    const root = parentElement.querySelector("div");
    if (root.dataset.drawn !== data) { root.innerHTML = data; root.dataset.drawn = data; }
    root.onclick = (event) => {
        const square = event.target.closest("[data-name]");
        if (square) setTriggerValue("clicked", square.dataset.name);
    };
}
""",
    isolate_styles=False,
)


def choose() -> tuple[str, str, pd.Timestamp]:
    """Controls of the page: business, visitors, month."""
    business = st.segmented_control(
        "My business", list(BUSINESSES), key="business", default="Guided tours", required=True, wrap=True,
        format_func=lambda name: f":material/{BUSINESSES[name]['icon']}: {name}",
    )
    second, third = st.columns([2, 1])
    group = second.segmented_control(
        "The visitors I want", list(PEOPLE), key="group", default="French-speaking", required=True, wrap=True
    )
    months = list(facts.load_forecast(group).index)
    # Opens on the busiest month of the first group; a click on the line changes it.
    st.session_state.setdefault("month", facts.load_forecast(group)["forecast"].idxmax())
    month = third.selectbox(
        "Month", months, format_func=lambda date: f"{date:%B %Y}", key="month", filter_mode=None
    )
    return business, group, month


def describe_business(business: str, group: str, month: pd.Timestamp) -> tuple[str, str]:
    """Key figure of a business, and the sentence that explains it."""
    item = BUSINESSES[business]["item"]
    own, everyone = facts.load_spending(group).loc[item]
    difference = 100 * (own / everyone - 1)
    subject = "the whole trip" if item == "Whole trip" else item.lower()
    text = (
        f"spent by one visitor on {subject}{'' if item == 'Whole trip' else ' per trip'}, {abs(difference):.0f}% {'more' if difference > 0 else 'less'} than the average "
        "foreign visitor."
    )
    regions = facts.load_regions(group)
    nights = regions[regions["date"] == month].set_index("prefecture")["nights"]
    if business == "Hotel":
        text += f" About {sg.round_nights(nights.sum())} hotel nights expected in {month:%B}."
    elif business == "Travel agency":
        best = nights.drop(CLASSIC_ROUTE).nlargest(2).index
        text += f" Beyond Tokyo, Kyoto and Osaka, {sg.join_words(list(best))} lead in {month:%B}."
    else:
        areas = [SHORT_AREAS.get(name, name) for name in facts.load_tokyo(group, "area")[0].index[:2]]
        text += f" Most visited areas in Tokyo: {sg.join_words(areas)}."
    return f"¥{round(own, -2):,.0f}", text


def find_changes(business: str, group: str) -> set[str]:
    """What the user has just changed: these parts of the page are animated."""
    choice = {"business": business, "group": group}
    before = st.session_state.get("last_choice", choice)
    st.session_state["last_choice"] = choice
    return {name for name in choice if choice[name] != before[name]}


def show_when(group: str, month: pd.Timestamp, is_new: bool) -> None:
    """Main sentence of the page: visitors expected in the month."""
    forecast = facts.load_forecast(group)
    row, average = forecast.loc[month], forecast["forecast"].mean()
    ratio, rank = row["forecast"] / average, int(forecast["forecast"].rank(ascending=False)[month])
    if rank == 1:
        level = f"The busiest of the next 12 months: {ratio:.1f} times an average month."
    elif rank == 12:
        level = f"The quietest of the next 12 months: {100 - 100 * ratio:.0f}% below an average month."
    else:
        level = f"Number {rank} of the next 12 months, {sg.format_change(100 * ratio - 100)} against an average month."
    growth = 100 * (row["forecast"] / row["naive"] - 1)
    change = "About the same as" if abs(growth) < 0.5 else f"{sg.format_change(growth)} compared with"
    st.html(
        sg.draw_scene(
            f"{month:%B %Y} should bring about {sg.round_nights(row['forecast'])} {PEOPLE[group]} to Japan.",
            f"{change} {month - pd.DateOffset(years=1):%B %Y}. Likely range: "
            f"{sg.round_nights(row['low'])} to {sg.round_nights(row['high'])} (80% interval). {level}",
            is_new,
        )
    )


def show_year(group: str, month: pd.Timestamp) -> None:
    forecast = facts.load_forecast(group)

    def pick_month() -> None:
        points = st.session_state[chart_key]["selection"]["points"]
        if points:
            st.session_state["month"] = forecast.index[points[0]["point_index"]]

    with st.container(key="board_year"):
        # A new key for each month: the same bar can then be clicked again later.
        st.subheader("The next 12 months")
        chart_key = f"year_{group}_{month:%Y%m}"
        st.plotly_chart(
            plots.plot_year(forecast, month, GROUP_COLORS[group]),
            key=chart_key, on_select=pick_month, selection_mode="points", config=CHART,
        )
        st.caption("Click a bar to change the month.")


def show_check(group: str) -> None:
    check = facts.load_check(group)
    scores = facts.load_scores()
    errors = scores[(scores["series"] == group) & (scores["set"] == "final test")].set_index("model")["mape"]
    own, simple = errors["LightGBM"], errors["Same month last year"]
    inside = check["actual"].between(check["low"], check["high"]).sum()
    worst = (check["forecast"] / check["actual"] - 1).abs().idxmax()
    gap = 100 * (check["forecast"].sum() / check["actual"].sum() - 1)
    if own < simple:
        verdict = f"Copying last year would have been wrong by {simple:.0f}%: the model helps."
    else:
        verdict = f"Copying last year would have been wrong by only {simple:.0f}%: for this group, the model did not help."

    with st.container(key="board_check"):
        st.subheader("Can you trust it? Forecast against reality")
        st.html(
            f'<p class="lead">The model was sent back to October {check.index.min().year} and asked for the 12 months '
            "that followed, without seeing them. Here is what really happened.</p>"
        )
        chart, words = st.columns([2, 1], gap="large")
        chart.plotly_chart(plots.plot_check(check, GROUP_COLORS[group]), key="check_chart", config=CHART)
        words.html(
            f'<p class="big">±{own:.0f}%</p><p>Average error of a month. {verdict}</p>'
            f"<p>Over the 12 months, the total was {abs(gap):.0f}% too {'high' if gap > 0 else 'low'}. "
            f"Worst month: {worst:%B %Y}. Reality was inside the likely range {inside} times out of 12.</p>"
        )
        with st.expander("See the 12 months"):
            table = check[["forecast", "actual"]].assign(error=100 * (check["forecast"] / check["actual"] - 1))
            table.index = table.index.strftime("%B %Y")
            table.columns = ["Forecast", "Reality", "Error"]
            st.dataframe(
                table.rename_axis("Month").style.format({"Forecast": "{:,.0f}", "Reality": "{:,.0f}", "Error": "{:+.0f}%"})
            )


def show_log(group: str) -> None:
    """Forecasts published since the app is online, next to the figures published afterwards."""
    log, known = facts.load_log(group)
    if log.empty:
        return
    with st.container(key="board_log"):
        st.subheader("Forecasts kept since the start")
        if known.empty:
            st.html(
                f'<p class="lead">Every published forecast is kept and never changed. The first one was made on '
                f"{log['published_on'].min():%d %B %Y}. Its first month to check is {log['date'].min():%B %Y}: the real "
                "figure will appear here once JNTO has published it.</p>"
            )
            return
        # A month is forecast up to 12 times: the table shows the first one, made with the longest notice.
        first = known.drop_duplicates("date", keep="first").set_index("date")
        st.html(
            f'<p class="lead">Every published forecast is kept and never changed. Average error so far: '
            f"{first['forecast_error'].abs().mean():.0f}%, against {first['naive_error'].abs().mean():.0f}% when copying last "
            f"year. Reality was inside the likely range {first['inside'].sum()} times out of {len(first)}.</p>"
        )
        table = first[["published_on", "forecast", "actual", "forecast_error"]].sort_index(ascending=False)
        table.index = table.index.strftime("%B %Y")
        table["published_on"] = table["published_on"].dt.strftime("%d %B %Y")
        table.columns = ["Published on", "Forecast", "Reality", "Error"]
        st.dataframe(
            table.rename_axis("Month").style.format({"Forecast": "{:,.0f}", "Reality": "{:,.0f}", "Error": "{:+.0f}%"})
        )


def show_zoom(group: str, month: pd.Timestamp, rows: pd.DataFrame, name: str) -> None:
    """Window opened by a click on the map: one prefecture, one month."""
    row, rank = rows.loc[name], rows.index.get_loc(name) + 1
    regions = facts.load_regions(group)
    year = regions[regions["prefecture"] == name].set_index("date")["nights"]
    real = facts.load_real_nights(group).loc[month.month, name]
    st.html(
        sg.draw_zoom(
            rank, row,
            {
                "Likely range (80%)": f"{row['low']:,.0f} to {row['high']:,.0f}",
                f"Real figure, {month:%B} {facts.LAST_FULL_YEAR}": "not published" if pd.isna(real) else f"{real:,.0f}",
                "Share of the nights in Japan": f"{row['share']:.1f}%",
                "Rank": f"{rank} of {len(rows)} prefectures",
                "Compared with its average month": sg.format_change(row["change"]),
                "Busiest month": f"{year.idxmax():%B %Y} ({year.max():,.0f})",
                "Quietest month": f"{year.idxmin():%B %Y} ({year.min():,.0f})",
            },
        )
    )
    st.caption(
        f"{PEOPLE[group]}. The expected figure is the exact output of the model, not an exact prediction: look at the "
        f"range. {facts.LAST_FULL_YEAR} is the last year that can be compared, because the survey changed in 2026."
    )


def show_where(group: str, month: pd.Timestamp) -> None:
    regions = facts.load_regions(group)
    average = regions.groupby("prefecture")["nights"].mean()
    rows = regions[regions["date"] == month].set_index("prefecture").sort_values("nights", ascending=False)
    rows["change"] = 100 * (rows["nights"] / average - 1)
    with st.container(key="board_where"):
        st.subheader(f"Where they will sleep in {month:%B}")
        st.html(
            '<p class="lead">Hotel nights by prefecture. The map is simplified: one square per prefecture, '
            "numbered like the table. Click a square to see its figures.</p>"
        )
        left, right = st.columns([1.35, 1], gap="large")

        def follow_square() -> None:
            st.session_state["prefecture"] = st.session_state["japan_map"]["clicked"]

        with left:
            clicked = CLICKABLE_MAP(data=sg.draw_map(rows), key="japan_map", on_clicked_change=follow_square).clicked
        if clicked:
            st.dialog(f"{clicked}, {month:%B %Y}")(show_zoom)(group, month, rows, clicked)
        right.html(sg.draw_ranking(rows))
        names = list(average.sort_values(ascending=False).index)
        st.session_state.setdefault("prefecture", "Kyoto")  # a click on the map changes it
        choice = st.selectbox("Follow one prefecture over the year", names, key="prefecture", filter_mode=None)
        st.plotly_chart(
            plots.plot_region_year(regions[regions["prefecture"] == choice].set_index("date"), GROUP_COLORS[group]),
            key="region_chart", config=CHART,
        )
        st.caption(
            f"Use it to compare places and seasons, not to count guests: on past years, one month in a large prefecture "
            f"was wrong by {facts.load_regional_error(group):.0f}% on average. Hotels with 10 employees or more. "
            "The seasons of each prefecture come from 2025 only, so one-off events of that year may show."
        )


def show_who(group: str) -> None:
    with st.container(key="board_who"):
        st.subheader("What they choose in Tokyo, by age")
        topic = st.segmented_control(
            "Show", ["Areas", "Activities"], default="Areas", key="topic", label_visibility="collapsed"
        )
        share, answers = facts.load_tokyo(group, "activity" if topic == "Activities" else "area")
        share = share.rename(index=SHORT_AREAS).head(10)
        gap = share[facts.AGES[0]] - share[facts.AGES[-1]]
        st.html(
            f'<p class="lead">Share of visitors to Tokyo. {gap.idxmax()} loses the most with age. '
            f"{gap.abs().idxmin()} attracts every age almost equally.</p>"
            + sg.draw_heat_table(share, facts.AGES, topic[:-1] if topic == "Areas" else "Activity")
        )
        counts = ", ".join(f"{count:,.0f} aged {age.replace('-', ' to ')}" for age, count in answers.items())
        warning = " Very few answers aged 45+: read that column with care." if answers.iloc[-1] < MIN_ANSWERS else ""
        st.caption(f"Answers, 2023 to 2025: {counts}. The survey is not weighted.{warning}")


def show_spending(business: str, group: str) -> None:
    spending = facts.load_spending(group)
    item = BUSINESSES[business]["item"]
    people = PEOPLE[group]
    visitors = facts.load_forecast(group)["forecast"].sum()
    own, everyone = spending.loc[item]
    market = visitors * own
    amount = f"¥{market / 1e9:,.0f} billion" if market >= 1e10 else f"¥{market / 1e9:,.1f} billion"
    difference = 100 * (own / everyone - 1)
    order = ["Accommodation", "Food and drink", "Shopping", "Transport", "Leisure", "Tours and guides"]
    with st.container(key="board_spend"):
        st.subheader("What one visitor spends in Japan")
        st.html(
            '<p class="lead">Average per trip, 2023 to 2025. The thin mark shows the average of all foreign visitors. '
            "Tours and guides are part of leisure.</p>"
        )
        left, right = st.columns([1.35, 1], gap="large")
        rows = spending.loc[order]
        left.html(sg.draw_bars(rows["group"], rows["all"], order if item == "Whole trip" else [item], "yen"))
        right.html(
            f'<p class="big">{amount}</p><p>What {people} could spend on '
            f"{'the whole trip' if item == 'Whole trip' else item.lower()} over the next 12 months, in all of Japan: "
            f"about {sg.round_nights(visitors)} expected visitors at ¥{round(own, -2):,.0f} each. That is {abs(difference):.0f}% "
            f"{'more' if difference > 0 else 'less'} per person than the average foreign visitor.</p>"
            "<p>This is the size of the whole market, not what one company can earn.</p>"
        )


def show_wishes(group: str) -> None:
    wishes = facts.load_wishes(group).head(7)
    with st.container(key="board_wishes"):
        st.subheader("What they want to do next time")
        st.html(
            '<p class="lead">Bar: share who did it on this trip. Black mark: share who want to do it next time. '
            "The wider the gap, the more the wish is unmet. The three widest gaps are in full colour.</p>"
            + sg.draw_bars(wishes["did"], wishes["wants_next"], list(wishes.index[:3]), "percent")
        )
        st.caption(
            "A wish is not a sale. From 2019 to 2025, a wide gap one year did not lead to more visitors doing the activity "
            "the next year: the price, the time or the offer may be missing. Use this list to choose what to test first."
        )


def make_advice(business: str, group: str) -> dict[str, str]:
    """Simple rules applied to the numbers of the page."""
    texts = BUSINESSES[business]
    forecast = facts.load_forecast(group)["forecast"]
    ratio = forecast / forecast.mean()
    busy = [f"{date:%B}" for date in ratio[ratio >= BUSY].index]
    quiet = [f"{date:%B}" for date in ratio[ratio <= QUIET].index]
    advice = {}
    if busy:
        advice["Get ready"] = f"{texts['busy']} for {sg.join_words(busy)}: at least 15% busier than an average month."
    if quiet:
        verb = "is" if len(quiet) == 1 else "are"
        advice["Fill the gaps"] = f"{sg.join_words(quiet)} {verb} at least 25% quieter: {texts['quiet']}."

    areas, _ = facts.load_tokyo(group, "area")
    best = [f"{SHORT_AREAS.get(name, name)} ({share:.0f}%)" for name, share in areas["all"].head(3).items()]
    advice["Be in the right area"] = f"In Tokyo, {sg.join_words(best)} see the most visitors."

    regions = facts.load_regions(group).pivot(index="date", columns="prefecture", values="nights")
    beyond = regions.sum().drop(CLASSIC_ROUTE).nlargest(2).index
    peaks = [f"{name} (best month: {regions[name].idxmax():%B})" for name in beyond]
    advice["Look further"] = f"Beyond Tokyo, Kyoto and Osaka, the largest markets are {sg.join_words(peaks)}."

    wishes = facts.load_wishes(group)
    ideas = wishes[wishes.index.isin(texts["ideas"]) & (wishes["gap"] > 0)]
    if len(ideas):
        first = ideas.iloc[0]
        advice["Test an idea"] = (
            f"{ideas.index[0]}: {first['did']:.0f}% did it, {first['wants_next']:.0f}% want it next time. "
            "Start small and measure the bookings."
        )
    return advice


def show() -> None:
    with st.container(key="hero"):
        st.html('<h1 class="brand">Inbound Line</h1>')
        business, group, month = choose()
        changes = find_changes(business, group)
        show_when(group, month, "group" in changes)
    st.html(sg.set_colors(GROUP_COLORS[group]))
    texts = BUSINESSES[business]
    st.html(sg.draw_key_figure(texts["icon"], texts["title"], *describe_business(business, group, month), bool(changes)))
    show_year(group, month)
    with st.container(key="board_plan"):
        st.subheader("Your plan for the year")
        st.html(sg.draw_advice(make_advice(business, group)))
    sections = {
        "where": lambda: show_where(group, month),
        "who": lambda: show_who(group),
        "spending": lambda: show_spending(business, group),
        "wishes": lambda: show_wishes(group),
    }
    for name in texts["sections"]:
        sections[name]()
    show_check(group)
    show_log(group)
