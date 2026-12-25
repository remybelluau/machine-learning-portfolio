"""One page per carmaker, to prepare a customer meeting.

    python src/accounts.py

The pages are written in accounts/ from the public results of the project.
Each point comes from a rule below, not from an opinion. The local data (JADA)
is never used, so the pages can be published.
"""

import matplotlib.pyplot as plt
import pandas as pd

import charts
import cpower
from analysis import export_share, load_breaks, load_volumes, monthly
from config import ACCOUNTS_DIR, CPOWER_FILE, FORECASTS_FILE, H2POWER_FILE, JAPAN, MAKERS, MIX_FILE
from config import PRODUCTION_REGIONS, SCORES_FILE

# --- Rules --------------------------------------------------------------------
BIG_MOVE = 5  # % of change that deserves a question
SMALL_REGION = 3  # % of production under which a region is not commented
SHARE_MOVE = 1  # points of market share of electric or plug-in cars in one year
EXPORT_MOVE = 2  # points of export share in one year


def pct(new: float, old: float) -> float:
    return 100 * (new / old - 1) if old else float("nan")


def show(units: float) -> str:
    return f"{units:,.0f}"


def show_pct(value: float) -> str:
    return "-" if pd.isna(value) else f"{round(value, 1) + 0.0:+.1f}%".replace("+0.0%", "0.0%")


def md_table(header: list[str], rows: list[list[str]]) -> str:
    lines = [header, ["---"] + ["---:"] * (len(header) - 1), *rows]
    return "\n".join("| " + " | ".join(line) + " |" for line in lines)


def forecast_error() -> float:
    """Average error of the chosen model on a 12-month total, in %, on the test period."""
    scores = pd.read_csv(SCORES_FILE)
    return scores.loc[(scores["block"] == "test") & scores["chosen"], "error_12_months_pct"].item()


def load_inputs() -> dict:
    """Everything the pages need. Stops if the results are not from the same month."""
    volumes = load_volumes()
    inputs = {
        "volumes": volumes,
        "breaks": load_breaks(),
        "forecasts": pd.read_csv(FORECASTS_FILE, parse_dates=["last_known_month", "month"]),
        "cpower": pd.read_csv(CPOWER_FILE, parse_dates=["last_known_month", "month"]),
        "mix": pd.read_csv(MIX_FILE, parse_dates=["start", "end"]),
        "h2power": pd.read_csv(H2POWER_FILE),
        "last": volumes["month"].max(),
        "forecast_error": forecast_error(),
    }
    for name in ("forecasts", "cpower"):
        if not inputs[name]["last_known_month"].eq(inputs["last"]).all():
            raise SystemExit("The forecasts are older than the data: run src/forecast.py, then src/cpower.py.")
    inputs["tanks_now"] = cpower.last_year_demand(volumes, inputs["mix"], cpower.load_assumptions())
    return inputs


# --- Calculations ---------------------------------------------------------------
def regions_table(maker: str, data: dict) -> pd.DataFrame:
    """Production by region: last 12 months, 12 months before, next 12 months."""
    built = monthly(data["volumes"], "production", ["maker", "region"])[maker]
    ahead = data["forecasts"].query("maker == @maker and indicator == 'production'")
    ahead = ahead[ahead["month"] <= data["last"] + pd.DateOffset(months=12)]
    table = pd.DataFrame({"before": built.iloc[-24:-12].sum(), "now": built.iloc[-12:].sum(),
                          "next": ahead.groupby("region")["central"].sum()})
    table = table.reindex(PRODUCTION_REGIONS).fillna(0)
    table = table[table[["before", "now"]].sum(axis=1) > 0]
    table["change"] = [pct(row.now, row.before) for row in table.itertuples()]
    table["next_change"] = [pct(row.next, row.now) for row in table.itertuples()]
    table["share"] = 100 * table["now"] / table["now"].sum()
    return table


def events(maker: str, data: dict) -> pd.DataFrame:
    """Known events of this carmaker in the two years that we compare."""
    breaks = data["breaks"]
    start = data["last"] - pd.DateOffset(months=23)
    return breaks[(breaks["maker"] == maker) & (breaks["end"] >= start) & (breaks["start"] <= data["last"])]


def not_comparable(maker: str, data: dict) -> set[str]:
    """Regions whose way of counting changed: their change is not a real one."""
    found = events(maker, data)
    return set(found.loc[found["type"].isin(["method", "structure"]), "region"])


def outlook(maker: str, data: dict) -> pd.DataFrame:
    """Next 12 months, all regions together."""
    ahead = data["forecasts"].query("maker == @maker and indicator == 'production'")
    ahead = ahead[ahead["month"] <= data["last"] + pd.DateOffset(months=12)]
    return ahead.groupby("month")[["low_scenario", "central", "high_scenario"]].sum()


def tanks(maker: str, data: dict) -> pd.DataFrame:
    """Tanks of the last and next 12 months, central scenario."""
    ahead = data["cpower"].query("maker == @maker and volume_scenario == 'central' "
                                 "and electrification_scenario == 'central'")
    ahead = ahead[ahead["month"] <= data["last"] + pd.DateOffset(months=12)]
    products = [cpower.TANK, cpower.PRESSURISED]
    table = pd.DataFrame({"now": data["tanks_now"].loc[maker][products].sum(),
                          "next": ahead.groupby("product")["units"].sum()}).loc[products]
    table["change"] = [pct(row.next, row.now) for row in table.itertuples()]
    return table


def mix_changes(maker: str, data: dict) -> pd.DataFrame:
    """Share of cars without tank and of plug-in hybrids, by market, in %."""
    mix = data["mix"].query("maker == @maker")
    if maker == "Toyota":  # one figure for all the markets outside Japan
        mix = mix[mix["market"].isin([JAPAN, "North America"])].replace({"market": {"North America": "outside Japan"}})
    # From the number of cars: the percentages of the file are already rounded, and rounding twice can change the result
    mix = mix.assign(without_tank_pct=100 * mix["without_tank"] / mix["sales"],
                     plug_in_hybrid_pct=100 * mix["plug_in_hybrid"] / mix["sales"])
    return mix.pivot(index="market", columns="period", values=["without_tank_pct", "plug_in_hybrid_pct"])


# --- Points to discuss ----------------------------------------------------------
def known_causes(known: pd.DataFrame, region: str) -> str:
    """Documented events that may explain a change in this region."""
    found = known[(known["region"] == region) & known["type"].isin(["context", "one-off"])]
    return "".join(f" Known event: {row.cause.rstrip('.')} ([source]({row.source}))." for row in found.itertuples())


def talking_points(maker: str, data: dict) -> list[tuple[str, str]]:
    """(fact, question to ask). Every fact is calculated, every cause has a source."""
    points = []
    regions, known = regions_table(maker, data), events(maker, data)
    skipped = not_comparable(maker, data)

    moves = regions[(regions["share"] >= SMALL_REGION) & (regions["change"].abs() >= BIG_MOVE)]
    moves = moves.drop(index=[region for region in skipped if region in moves.index])
    moves = moves.assign(size=(moves["now"] - moves["before"]).abs()).sort_values("size", ascending=False)
    for region, row in moves.iterrows():
        fact = (f"**{region}: production {'rose' if row.change > 0 else 'fell'} by {abs(row.change):.1f}%** "
                f"over 12 months ({row.now - row.before:+,.0f} vehicles).")
        fact += known_causes(known, region)
        if row.change > 0:
            question = "Is this growth planned to last? Do the plants need more parts, or a second source?"
        else:
            question = "Which models and plants are concerned? Are the volumes in the contracts still right?"
        points.append((fact, question))

    # A change smaller than the usual error of the forecast is not a signal
    future = regions[(regions["share"] >= SMALL_REGION) & (regions["next_change"].abs() > data["forecast_error"])]
    for region, row in future.drop(index=moves.index.intersection(future.index)).iterrows():
        fact = (f"**{region}: we expect {show_pct(row.next_change)} over the next 12 months** (central forecast, "
                f"{row.next - row.now:+,.0f} vehicles)." + known_causes(known, region))
        points.append((fact, "Is this in line with your own production plan?"))

    period = data["mix"].query("maker == @maker and period == 'recent'").groupby("market")[["start", "end"]].first()
    mix = mix_changes(maker, data)
    for market, row in mix.iterrows():
        dates = period.iloc[0] if market not in period.index else period.loc[market]
        months = f"({dates['start']:%B} to {dates['end']:%B %Y})"
        gain = row["without_tank_pct", "recent"] - row["without_tank_pct", "year_before"]
        if abs(gain) >= SHARE_MOVE:
            fact = (f"**Cars without a fuel tank, {market}: {row['without_tank_pct', 'recent']:.1f}% of sales** {months}, "
                    f"against {row['without_tank_pct', 'year_before']:.1f}% one year before.")
            points.append((fact, "Which models come next, and which ones keep a petrol engine?" if gain > 0 else
                           "Do hybrids replace these electric cars? Which tanks will they need?"))
        gain = row["plug_in_hybrid_pct", "recent"] - row["plug_in_hybrid_pct", "year_before"]
        if gain >= SHARE_MOVE:
            fact = (f"**Plug-in hybrids, {market}: {row['plug_in_hybrid_pct', 'recent']:.1f}% of sales** {months}, "
                    f"against {row['plug_in_hybrid_pct', 'year_before']:.1f}% one year before.")
            if maker == "Nissan" and market == "China":
                fact += " This share is partly an assumption: Nissan does not publish the split of the NX8."
            points.append((fact, "Who supplies the pressurised tanks of these models? When is the next request for quotation?"))

    share = export_share(data["volumes"])[maker]
    gain = share.iloc[-1] - share.iloc[-13]
    if abs(gain) >= EXPORT_MOVE:
        points.append((f"**Exports: {share.iloc[-1]:.0f}% of the cars built in Japan leave the country** "
                       f"({gain:+.0f} points in one year).",
                       "Which plants in Japan depend on exports? Could this production move abroad?"))
    return points


def warnings(maker: str, data: dict) -> list[str]:
    """What the reader must know before quoting a figure."""
    regions, found = regions_table(maker, data), []
    for row in events(maker, data).itertuples():
        if row.type in ("method", "structure"):
            found.append(f"**{row.region}, change in the way of counting:** {row.cause.rstrip('.')}. Do not quote the "
                         "change of this region, nor the change of the total, as a real trend.")
        elif row.type == "one-off":
            found.append(f"**{row.region}, one-off event:** {row.cause} ([source]({row.source})). Part of the growth "
                         "expected next year is only a return to normal.")
    found.append(f"**Forecasts:** in our test, the total of 12 months was wrong by {data['forecast_error']:.1f}% on average. "
                 "An expected change smaller than that is not a signal.")
    if abs(regions["change"].get("China", 0)) >= 20:
        found.append("**China:** production is changing fast, so the forecast for this region is very uncertain.")
    if maker == "Toyota":
        found.append("Toyota gives one share of electric cars for all the markets outside Japan. Daihatsu and Hino are not "
                     "included.")
    if maker == "Nissan":
        found.append("Nissan does not publish its models outside Japan, the United States, Europe and China: no electric "
                     "car is counted there. The split of the NX8 in China is an assumption. In Japan, the shares leave out kei "
                     "cars, such as the electric Sakura.")
    found.append("Tanks are the demand of the carmaker, for all suppliers. The last 12 months are estimated with the share of "
                 "electric cars of today. SCR systems are not estimated here.")
    return [text if text.endswith((".", ")")) else text + "." for text in found]


# --- Page -----------------------------------------------------------------------
def write_sheet(maker: str, data: dict) -> str:
    last, volumes = data["last"], data["volumes"]
    regions, total, future = regions_table(maker, data), {}, outlook(maker, data)
    skipped = not_comparable(maker, data)
    mark = {region: " (1)" if region in skipped else "" for region in regions.index}
    total_mark = " (1)" if skipped & set(regions.index) else ""

    rows = [["Production, worldwide" + total_mark, show(regions["now"].sum()),
             show_pct(pct(regions["now"].sum(), regions["before"].sum()))]]
    for name, indicator in (("Sales in Japan", "sales"), ("Exports from Japan", "exports")):
        total = monthly(volumes, indicator, "maker")[maker]
        rows.append([name, show(total.iloc[-12:].sum()), show_pct(pct(total.iloc[-12:].sum(), total.iloc[-24:-12].sum()))])
    key_figures = md_table(["", "Last 12 months", "Change in one year"], rows)

    by_region = md_table(
        ["Region of production", "Last 12 months", "Change in one year", "Next 12 months (central)", "Expected change"],
        [[region + mark[region], show(row.now), show_pct(row.change), show(row.next) if row.next else "-",
          show_pct(row.next_change) if row.next else "-"] for region, row in regions.iterrows()])

    parts = tanks(maker, data)
    demand = md_table(["Part", "Last 12 months (estimate)", "Next 12 months (central)", "Change"],
                      [[product, show(row.now), show(row.next), show_pct(row.change)] for product, row in parts.iterrows()])

    points = talking_points(maker, data)
    discussion = "\n".join(f"{number}. {fact}\n   *Ask:* {question}" for number, (fact, question) in enumerate(points, 1))
    low, high = future["low_scenario"].sum(), future["high_scenario"].sum()

    hydrogen = f"The files of {maker} do not show hydrogen cars on their own: no figure here."
    if maker == "Toyota":
        cars = data["h2power"].query("vehicle_type == 'Toyota car' and year == 2030").set_index("scenario")["vehicles"]
        hydrogen = (f"Toyota hydrogen cars sold in Japan in 2030: {show(cars['low'])} (low), {show(cars['central'])} "
                    f"(central), {show(cars['high'])} (high). The volumes to watch are those of trucks. See the "
                    "[H2-Power notebook](../notebooks/05_h2power_hydrogen.ipynb).")

    note = "\n(1) The way of counting changed: see *Before you quote a figure*.\n" if total_mark else ""
    cautions = "\n".join(f"- {text}" for text in warnings(maker, data))
    return f"""# {maker}: account sheet

*Data to {last:%B %Y}. Page written by [src/accounts.py](../src/accounts.py): do not edit it by hand.*

## In short

{key_figures}
{note}
![{maker}: monthly production and forecast]({maker.lower()}.png)

## Where are the cars built?

{by_region}

Total for the next 12 months: **{show(future["central"].sum())} vehicles**, from {show(low)} (low scenario) to {show(high)}
(high scenario).

## What does it mean for fuel systems?

{demand}

**Hydrogen.** {hydrogen}

## Points to discuss

{discussion or "No change is large enough to trigger a point this month."}

## Before you quote a figure

{cautions}

---
Sources: monthly files of {maker}. A region gets a point when its production changes by {BIG_MOVE}% or more and it makes at
least {SMALL_REGION}% of the total, or when the expected change is larger than the usual error of the forecast; a market when its share of electric or plug-in cars moves by {SHARE_MOVE} point or more;
exports when their share moves by {EXPORT_MOVE} points or more. The questions are suggestions, written in advance for each rule.
"""


def main() -> None:
    charts.set_style()
    ACCOUNTS_DIR.mkdir(exist_ok=True)
    data = load_inputs()
    for maker in MAKERS:
        (ACCOUNTS_DIR / f"{maker.lower()}.md").write_text(write_sheet(maker, data), encoding="utf-8", newline="\n")
        history = monthly(data["volumes"], "production", "maker")[maker].iloc[-36:]
        figure = charts.plot_production_outlook(history, outlook(maker, data), maker)
        figure.savefig(ACCOUNTS_DIR / f"{maker.lower()}.png", dpi=130, bbox_inches="tight", metadata={"Software": None})
        plt.close(figure)
        print(f"accounts/{maker.lower()}.md")


if __name__ == "__main__":
    main()
