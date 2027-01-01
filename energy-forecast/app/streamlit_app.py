"""Tokyo power forecast: the electricity demand of tomorrow, and how good the past forecasts were.

    streamlit run app/streamlit_app.py

The app trains nothing. It reads the forecasts written every morning by src/forecast_daily.py, on the branch energy-daily of
GitHub, or in data/daily/ when that branch cannot be read. The real demand is read from TEPCO when the page is opened: it is
shown with its source and never stored in this project.
"""
import sys
import urllib.error
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

PROJECT = Path(__file__).resolve().parents[1]
if str(PROJECT / "src") not in sys.path:
    sys.path.append(str(PROJECT / "src"))

import tepco

ONLINE = "https://raw.githubusercontent.com/remybelluau/machine-learning-portfolio/energy-daily/"
LOCAL = PROJECT / "data" / "daily"
CODE = "https://github.com/remybelluau/machine-learning-portfolio/tree/main/energy-forecast"
DAY = pd.Timedelta(days=1)
THIN = "\u202f"
MONTHS_FR = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]
DAYS_FR = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]


# --- Words and numbers in both languages ------------------------------------------------------------------------------
def french() -> bool:
    return (st.session_state.get("language") or st.query_params.get("lang")) == "fr"


def t(english: str, translation: str) -> str:
    return translation if french() else english


def number(value: float, digits: int = 0, unit: str = "") -> str:
    """12,345.6 MW in English, 12 345,6 MW in French."""
    text = f"{value + 1e-9:,.{digits}f}"  # 7.05 is stored as 7.0499...: without this it would give 7.0
    if french():
        text = text.translate({ord(","): THIN, ord("."): ","})
    return f"{text}{'' if unit == '%' and not french() else THIN}{unit}" if unit else text


def date(day: pd.Timestamp, weekday: bool = True) -> str:
    if french():
        text = f"{'1er' if day.day == 1 else day.day} {MONTHS_FR[day.month - 1]} {day.year}"
        return f"{DAYS_FR[day.day_of_week]} {text}" if weekday else text
    return f"{day:%A }{day.day} {day:%B %Y}" if weekday else f"{day.day} {day:%B %Y}"


def clock(hour: int) -> str:
    return f"{hour}{THIN}h" if french() else f"{hour}:00"


# --- Data -------------------------------------------------------------------------------------------------------------
def read(name: str, column: str) -> pd.DataFrame:
    """Online if possible. Otherwise the copy of the project, which may be older: the page then says so."""
    for place in (ONLINE, f"{LOCAL.as_posix()}/"):
        try:
            return pd.read_csv(place + name, parse_dates=[column], index_col=column)
        except (urllib.error.URLError, FileNotFoundError, TimeoutError):
            continue
    raise FileNotFoundError(name)


@st.cache_data(ttl="10m", show_spinner=False)
def load_days() -> tuple[pd.DataFrame, pd.DataFrame]:
    return read("days.csv", "day"), read("scores.csv", "day")


@st.cache_data(ttl="10m", show_spinner=False)
def load_half_hours(month: str) -> pd.DataFrame:
    return read(f"half_hours/{month}.csv", "start")


@st.cache_data(ttl="20m", show_spinner=False)
def load_real(month: str) -> pd.DataFrame | None:
    """TEPCO's own file. None when it cannot be read: the forecast is shown alone."""
    try:
        return tepco.read_bytes(tepco.get(tepco.URL.format(month.replace("-", ""))), month)
    except (OSError, ValueError):
        return None


def now() -> pd.Timestamp:
    return pd.Timestamp.now(tz="Asia/Tokyo").tz_localize(None)


# --- Charts -----------------------------------------------------------------------------------------------------------
def colours() -> dict:
    if st.context.theme.type == "dark":
        return {"blue": "#338ced", "orange": "#e76624", "ink": "#efefef", "grid": "#333333", "band": "51,140,237"}
    return {"blue": "#257de0", "orange": "#f47230", "ink": "#191919", "grid": "#e8e8e8", "band": "37,125,224"}


def style(figure: go.Figure, unit: str) -> go.Figure:
    c = colours()
    figure.update_layout(height=380, margin=dict(l=0, r=0, t=36, b=0), hovermode="x unified", separators=f",{THIN}" if french() else ".,",
                         legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0, traceorder="normal"), dragmode=False,
                         paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
    figure.update_yaxes(title=unit, gridcolor=c["grid"], zeroline=False, fixedrange=True)
    figure.update_xaxes(showgrid=False, fixedrange=True)
    return figure


def draw(figure: go.Figure, key: str) -> None:
    st.plotly_chart(figure, width="stretch", key=key, config={"displayModeBar": False})


def day_chart(half: pd.DataFrame, target: str, real: pd.Series | None) -> go.Figure:
    c, figure, values = colours(), go.Figure(), half / 1000
    for level, strength in ((95, 0.14), (80, 0.28)):
        low, high = values[f"{target}_published_low_{level}"], values[f"{target}_published_high_{level}"]
        figure.add_scatter(x=half.index, y=low, mode="lines", line_width=0, showlegend=False, hoverinfo="skip")
        figure.add_scatter(x=half.index, y=high, mode="lines", line_width=0, fill="tonexty", fillcolor=f"rgba({c['band']},{strength})",
                           name=t(f"{level}% interval", f"Intervalle à {level}{THIN}%"), customdata=low,
                           hovertemplate="%{customdata:.1f} – %{y:.1f} GW")
    figure.add_scatter(x=half.index, y=values[f"{target}_forecast"], mode="lines", line=dict(color=c["blue"], width=2.5),
                       name=t("Forecast", "Prévision"), hovertemplate="%{y:.1f} GW")
    if real is not None and real.notna().any():
        figure.add_scatter(x=real.index, y=real / 1000, mode="lines", line=dict(color=c["orange"], width=2.5),
                           name=t("Real (TEPCO)", "Réel (TEPCO)"), hovertemplate="%{y:.1f} GW")
    figure.update_xaxes(tickformat="%H:%M", hoverformat="%H:%M", dtick=3 * 3600 * 1000)
    return style(figure, "GW")


# --- Pages ------------------------------------------------------------------------------------------------------------
def made_at(line: pd.Series) -> str:
    made = pd.Timestamp(line["made_at"])
    when = f"{date(made, weekday=False)}, {made:%H:%M}"
    if line["kind"] == "live":
        return t(f"Made on {when}, before the market closed at 10:00.", f"Faite le {when}, avant la fermeture du marché à 10{THIN}h.")
    if line["kind"] == "late":
        return t(f"Made on {when}, after the market closed at 10:00. It uses only what was known at 9:00.",
                 f"Faite le {when}, après la fermeture du marché à 10{THIN}h. Elle utilise seulement ce qui était connu à 9{THIN}h.")
    return t("Rebuilt afterwards, with only what was known at 9:00 the day before. Not a real forecast.",
             f"Reconstituée après coup, avec seulement ce qui était connu à 9{THIN}h la veille. Ce n'est pas une vraie prévision.")


def tomorrow() -> None:
    days, _ = load_days()
    expected = now().normalize() + (DAY if now().hour >= 11 else 0 * DAY)
    if days.index[-1] < expected:
        st.warning(t(f"The daily update is late. The last forecast is for {date(days.index[-1])}.",
                     f"La mise à jour quotidienne est en retard. La dernière prévision est celle du {date(days.index[-1])}."))
    options = list(days.index[::-1][:60])
    day = st.selectbox(t("Day", "Jour"), options, format_func=date, key="day", width=320)
    line = days.loc[day]
    st.header(t(f"Electricity demand in the Tokyo area: {date(day)}", f"Demande d'électricité à Tokyo et alentour : {date(day)}"))
    st.caption(made_at(line))

    boxes = st.columns(4)
    hour = int(line["peak_hour"])
    boxes[0].metric(t("Highest hour", "Heure la plus chargée"), number(line["peak_mw"] / 1000, 1, "GW"))
    boxes[0].caption(t(f"from {clock(hour)} to {clock(hour + 1)}", f"de {clock(hour)} à {clock(hour + 1)}"))
    boxes[1].metric(t("Whole day", "Journée entière"), number(line["energy_gwh"], 0, "GWh"))
    boxes[1].caption(t(f"including {number(line['solar_gwh'], 0, 'GWh')} of solar power", f"dont {number(line['solar_gwh'], 0, 'GWh')} de solaire"))
    boxes[2].metric(t("Risk of a very high peak", "Risque de très forte pointe"), number(line["very_high_probability"] * 100, 0, "%"))
    level = number(line["very_high_level_mw"] / 1000, 1, "GW")
    boxes[2].caption(t(f"above {level}, exceeded on 10% of the days of this season in the last two years",
                       f"au-dessus de {level}, dépassé 10{THIN}% des jours de cette saison les deux années passées"))
    boxes[3].metric(t("Forecast temperature", "Température prévue"),
                    f"{number(line['temperature_min'])} / {number(line['temperature_max'], 0, '°C')}")
    boxes[3].caption(t("average of eight cities", "moyenne de huit villes"))
    if line["very_high_probability"] >= 0.3:
        st.warning(t("Alert: the peak may be very high.", "Alerte : la pointe peut être très forte."))
    if line["closure_effect_pct"]:
        effect = number(abs(line["closure_effect_pct"]), 0, "%")
        less = line["closure_effect_pct"] < 0
        st.info(t(f"Around Obon and New Year, many companies close. On this date, demand is usually {effect} {'lower' if less else 'higher'}: "
                  "the forecast takes it into account.",
                  f"Autour d'Obon et du Nouvel An, beaucoup d'entreprises ferment. À cette date, la demande est d'habitude {effect} plus "
                  f"{'basse' if less else 'haute'} : la prévision en tient compte."))

    half = load_half_hours(f"{day:%Y-%m}").loc[f"{day:%Y-%m-%d}"]
    real = load_real(f"{day:%Y-%m}") if day <= now() else None
    real = real.loc[f"{day:%Y-%m-%d}"] if real is not None else None
    if real is None and day <= now():
        st.caption(t("TEPCO's file cannot be read at the moment: the real demand is not shown.",
                     "Le fichier de TEPCO est inaccessible pour le moment : la demande réelle n'est pas affichée."))
    st.subheader(t("Demand by half-hour", "Demande par demi-heure"))
    draw(day_chart(half, "demand", None if real is None else real["demand"]), "demand")
    st.caption(t("The demand should stay inside the 80% interval 8 times out of 10, and inside the 95% interval 19 times out of 20.",
                 f"La demande devrait rester dans l'intervalle à 80{THIN}% 8 fois sur 10, et dans celui à 95{THIN}% 19 fois sur 20."))
    st.subheader(t("Solar power by half-hour", "Production solaire par demi-heure"))
    draw(day_chart(half, "solar", None if real is None else real["solar"]), "solar")
    with st.expander(t("Figures by half-hour (MW)", "Chiffres par demi-heure (MW)")):
        names = {"demand_forecast": t("Demand", "Demande"), "demand_published_low_80": t("Low 80%", "Bas 80 %"),
                 "demand_published_high_80": t("High 80%", "Haut 80 %"), "demand_published_low_95": t("Low 95%", "Bas 95 %"),
                 "demand_published_high_95": t("High 95%", "Haut 95 %"), "solar_forecast": t("Solar", "Solaire")}
        table = half[list(names)].rename(columns=names)
        table.index = table.index.strftime("%H:%M")
        st.dataframe(table.rename_axis(t("Start", "Début")), height=320)


def track_record() -> None:
    _, scores = load_days()
    st.header(t("Can this forecast be trusted?", "Peut-on faire confiance à cette prévision ?"))
    st.subheader(t("The final test: one full year", "Le test final : une année entière"))
    boxes = st.columns(3)
    final = pd.read_csv(PROJECT / "data" / "processed" / "final_score.csv").query("group == 'all days'").set_index("rule")
    boxes[0].metric(t("Average error of the model", "Erreur moyenne du modèle"), number(final.at["main model", "mape_pct"], 1, "%"))
    boxes[0].caption(number(final.at["main model", "mae_mw"], 0, "MW"))
    boxes[1].metric(t("Best simple rule", "Meilleure règle simple"), number(final.at["last_similar_day", "mape_pct"], 1, "%"))
    boxes[1].caption(t(f"{number(final.at['last_similar_day', 'mae_mw'], 0, 'MW')}: copy the last similar day",
                       f"{number(final.at['last_similar_day', 'mae_mw'], 0, 'MW')} : recopier le dernier jour semblable"))
    boxes[2].metric(t("Half-hours inside the 80% interval", f"Demi-heures dans l'intervalle à 80{THIN}%"),
                    number(pd.read_csv(PROJECT / "data" / "processed" / "final_intervals.csv").query("kind == 'all' and level == 80")["inside_pct"].iloc[0], 0, "%"))
    st.caption(t("December 2025 to November 2026. The rules of this test were written before the year was opened, and it was run once.",
                 "Décembre 2025 à novembre 2026. Les règles de ce test ont été écrites avant d'ouvrir l'année, et il a été lancé une seule fois."))

    st.subheader(t("Every day since", "Chaque jour depuis"))
    live = scores[scores["kind"] == "live"]
    if live.empty:
        st.info(t("No forecast made before 10:00 has been scored yet: this record starts with the daily update. The days below "
                  "were forecast after 10:00 or rebuilt afterwards, always with only what was known at 9:00.",
                  f"Aucune prévision faite avant 10{THIN}h n'a encore été notée : ce suivi commence avec la mise à jour quotidienne. Les jours "
                  f"ci-dessous ont été prévus après 10{THIN}h ou reconstitués après coup, toujours avec seulement ce qui était connu à 9{THIN}h."))
        shown = scores
    else:
        count = len(live)
        st.write(t(f"**{count} real forecasts**, made before 10:00 the day before: average error {number(live['mape_pct'].mean(), 1, '%')}, or "
                   f"{number(live['mae_mw'].mean(), 0, 'MW')} for the model, against {number(live['rule_mae_mw'].mean(), 0, 'MW')} for the simple rule.",
                   f"**{count} vraies prévisions**, faites avant 10{THIN}h la veille : erreur moyenne {number(live['mape_pct'].mean(), 1, '%')}, soit "
                   f"{number(live['mae_mw'].mean(), 0, 'MW')} pour le modèle et {number(live['rule_mae_mw'].mean(), 0, 'MW')} pour la règle simple."))
        shown = scores if st.toggle(t("Also show the other days", "Montrer aussi les autres jours"), value=count < 30) else live
    recent = shown.iloc[-60:]
    c, figure = colours(), go.Figure()
    for column, name, colour in (("rule_mae_mw", t("Simple rule", "Règle simple"), c["orange"]), ("mae_mw", t("Model", "Modèle"), c["blue"])):
        figure.add_scatter(x=recent.index, y=recent[column], name=name, mode="lines+markers", line=dict(color=colour, width=2),
                           marker_size=6, hovertemplate="%{y:,.0f} MW")
    figure.update_xaxes(tickformat="%d/%m", hoverformat="%d/%m/%Y")
    figure.update_yaxes(rangemode="tozero")
    draw(style(figure, "MW"), "errors")
    better = (recent["mae_mw"] < recent["rule_mae_mw"]).sum()
    st.caption(t(f"Average error of each day, last {len(recent)} days. The model was better on {better} of them.",
                 f"Erreur moyenne de chaque jour, {len(recent)} derniers jours. Le modèle a fait mieux {better} fois."))
    with st.expander(t("Figures by day", "Chiffres par jour")):
        kinds = {"live": t("before 10:00", "avant 10 h"), "late": t("after 10:00", "après 10 h"), "rebuilt": t("rebuilt", "reconstituée")}
        table = pd.DataFrame({t("Forecast made", "Prévision faite"): shown["kind"].map(kinds), t("Model (MW)", "Modèle (MW)"): shown["mae_mw"].round(),
                              t("Simple rule (MW)", "Règle simple (MW)"): shown["rule_mae_mw"].round(),
                              t("Error at the peak (MW)", "Erreur à la pointe (MW)"): shown["peak_error_mw"].round(),
                              t("Inside 80% interval (%)", "Dans l'intervalle à 80 % (%)"): shown["demand_inside_80_pct"].round()})
        table.index = table.index.strftime("%Y-%m-%d")
        st.dataframe(table[::-1].rename_axis(t("Day", "Jour")), height=320)


def method() -> None:
    st.header(t("How it works", "Comment ça marche"))
    st.markdown(t(f"""
**Who is it for?** An electricity retailer. Before 10:00 it buys the electricity that its customers will use the next day. A better
forecast means fewer late corrections. This app forecasts the whole Tokyo area, not the customers of one company.

**Every morning at about 9:00**
1. The program downloads the demand published by TEPCO and the weather forecast of the evening before.
2. It checks the files. If something is wrong, no forecast is made and this app says that the update is late.
3. A linear model gives a first forecast. LightGBM, a machine learning model, then corrects what is left.
4. The forecast is saved and never changed. It is scored once the day is over.

**What the model looks at:** the hour, the day and public holidays, the demand of the last two weeks, temperature, humidity, clouds and sun.

**Its weak points**
- August and September: about 1,400 to 1,500 MW of average error, against 929 MW over the year.
- Public holidays on weekdays: the 80% interval holds only 64% of the time.
- The days around Obon and New Year are corrected with the habits of 2016 to 2023. This was checked on one Obon and one New Year only.
- TEPCO corrects its figures later. A day is scored with the figures available at that moment.

This is a personal project, not an official forecast. Do not use it for a real purchase. [Code and full method]({CODE})
""", f"""
**Pour qui ?** Un fournisseur d'électricité. Avant 10{THIN}h, il achète l'électricité que ses clients utiliseront le lendemain. Une meilleure
prévision évite des corrections tardives. L'application prévoit toute la zone de Tokyo, pas les clients d'une seule entreprise.

**Chaque matin vers 9{THIN}h**
1. Le programme télécharge la demande publiée par TEPCO et la prévision météo de la veille au soir.
2. Il contrôle les fichiers. En cas de problème, aucune prévision n'est faite et l'application signale le retard.
3. Un modèle linéaire donne une première prévision. LightGBM, un modèle de machine learning, corrige ensuite ce qui reste.
4. La prévision est enregistrée et n'est plus jamais modifiée. Elle est notée une fois la journée terminée.

**Ce que le modèle regarde :** l'heure, le jour et les jours fériés, la demande des deux dernières semaines, la température, l'humidité, les
nuages et le soleil.

**Ses points faibles**
- Août et septembre : environ 1{THIN}400 à 1{THIN}500 MW d'erreur moyenne, contre 929 MW sur l'année.
- Les jours fériés en semaine : l'intervalle à 80{THIN}% ne tient que 64{THIN}% du temps.
- Les jours autour d'Obon et du Nouvel An sont corrigés avec les habitudes de 2016 à 2023. Vérifié sur un seul Obon et un seul Nouvel An.
- TEPCO corrige ses chiffres plus tard. Un jour est noté avec les chiffres disponibles à ce moment-là.

C'est un projet personnel, pas une prévision officielle. Ne l'utilisez pas pour un achat réel. [Code et méthode complète]({CODE})
"""))


# --- Frame ------------------------------------------------------------------------------------------------------------
st.set_page_config(page_title=t("Tokyo power forecast", "Prévision électrique de Tokyo"), page_icon=":material/bolt:", layout="wide")
if "language" not in st.session_state:
    st.session_state["language"] = "fr" if st.query_params.get("lang") == "fr" else "en"
with st.container(horizontal=True, horizontal_alignment="right"):
    st.segmented_control("Language / Langue", ["en", "fr"], key="language", required=True, label_visibility="collapsed",
                         format_func={"en": "English", "fr": "Français"}.get)
if st.query_params.get("lang", "en") != st.session_state["language"]:
    st.query_params["lang"] = st.session_state["language"]
st.navigation([st.Page(tomorrow, title=t("Forecast", "Prévision"), url_path="forecast", default=True),
               st.Page(track_record, title=t("Track record", "Fiabilité"), url_path="record"),
               st.Page(method, title=t("How it works", "Comment ça marche"), url_path="method")], position="top").run()
st.caption(t("Demand and solar output: © 東京電力 (TEPCO), processed for this project. Weather: Open-Meteo, CC BY 4.0.",
             "Demande et production solaire : © 東京電力 (TEPCO), données traitées pour ce projet. Météo : Open-Meteo, CC BY 4.0."))
