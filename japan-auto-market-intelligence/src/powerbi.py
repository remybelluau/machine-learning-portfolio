"""Files for Power BI: one Excel workbook with the tables of the report.

    python src/powerbi.py

Excel keeps the type of each column. With CSV files, a computer set in French
could read 2.5 as text, because it expects 2,5.

The main workbook only holds public data. JADA data goes to a second workbook,
in data/processed/local/, which is not in Git.
"""

import re

import pandas as pd
from openpyxl import Workbook
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.table import Table, TableStyleInfo

import accounts
import cpower
import h2power
from analysis import export_share, load_powertrain, load_volumes
from config import DASHBOARD_DIR, H2POWER_FILE, MAKERS, POWERBI_CHECK_FILE
from config import POWERBI_FILE, POWERBI_JADA_FILE, POWERTRAIN_FILE, PRODUCTION_REGIONS, REFERENCE_DIR, SCORES_FILE

PERIODS = {"recent": "Latest period", "year_before": "One year before"}


def date_table(first: pd.Timestamp, last: pd.Timestamp) -> pd.DataFrame:
    """One row per month. The Japanese fiscal year 2026 goes from April 2026 to March 2027."""
    table = pd.DataFrame({"month": pd.date_range(first, last, freq="MS")})
    month = table["month"].dt
    fiscal = month.year - (month.month < 4)
    return table.assign(year=month.year, quarter="Q" + month.quarter.astype(str), month_number=month.month,
                        month_name=month.strftime("%b"), fiscal_year=fiscal, fiscal_label="FY" + fiscal.astype(str))


def horizon(table: pd.DataFrame) -> pd.Series:
    first_year = table["month"] <= table["last_known_month"] + pd.DateOffset(months=12)
    return first_year.map({True: "Year 1", False: "Year 2"})


def plain(text: str) -> str:
    """Remove the Markdown of the account sheets: bold and links."""
    return re.sub(r" ?\(\[source\]\([^)]+\)\)", "", text).replace("**", "")


def build_tables() -> dict[str, pd.DataFrame]:
    """Tables of the report: descriptions (dim_) around figures (fact_)."""
    data = accounts.load_inputs()
    forecasts, demand = data["forecasts"], data["cpower"]
    assumptions, history = h2power.load_assumptions(), h2power.load_history()
    bass = h2power.fit_bass(h2power.hybrid_sales(history))
    scores = pd.read_csv(SCORES_FILE)

    mix = data["mix"].copy()
    # Toyota has one average for all the markets outside Japan: keep it once
    mix = mix[~((mix["maker"] == "Toyota") & mix["market"].isin(["Europe", "China", "Rest of the world"]))]
    mix.loc[(mix["maker"] == "Toyota") & (mix["market"] == "North America"), "market"] = "Outside Japan"
    # Nissan publishes 10 months for China and 7 for the others: compare averages by month
    months = (mix["end"].dt.year - mix["start"].dt.year) * 12 + mix["end"].dt.month - mix["start"].dt.month + 1
    for column in ("sales", "without_tank", "plug_in_hybrid"):
        mix[f"{column}_per_month"] = (mix[column] / months).round(1)

    tanks_now = data["tanks_now"].drop(columns="vehicles").stack().rename("units").reset_index()
    tanks_now.columns = ["maker", "region", "product", "units"]
    trucks = pd.DataFrame({name: h2power.truck_fleet(assumptions, bass, name) for name in h2power.SCENARIOS})
    points = [(maker, number, plain(fact), question) for maker in MAKERS
              for number, (fact, question) in enumerate(accounts.talking_points(maker, data), 1)]
    notes = [(maker, number, plain(text)) for maker in MAKERS
             for number, text in enumerate(accounts.warnings(maker, data), 1)]
    products = pd.read_csv(REFERENCE_DIR / "products.csv")

    return {
        "dim_date": date_table(data["volumes"]["month"].min(), forecasts["month"].max()),
        "dim_maker": pd.DataFrame({"maker": MAKERS, "sort_order": range(1, len(MAKERS) + 1)}),
        "dim_region": pd.DataFrame({"region": PRODUCTION_REGIONS, "sort_order": range(1, len(PRODUCTION_REGIONS) + 1)}),
        "dim_product": products[products["product"].isin(demand["product"])][["product", "product_line"]],
        "dim_scenario": pd.DataFrame({"scenario": h2power.SCENARIOS, "sort_order": [1, 2, 3]}),
        "fact_volumes": data["volumes"][["month", "maker", "region", "indicator", "vehicle_class", "units"]],
        "fact_forecasts": forecasts.assign(horizon=horizon(forecasts)).rename(
            columns={"low_scenario": "low", "high_scenario": "high"})[
            ["month", "maker", "region", "indicator", "horizon", "low", "central", "high"]],
        "fact_powertrain_mix": mix.assign(period=mix["period"].map(PERIODS))[
            ["maker", "market", "period", "sales_per_month", "without_tank_per_month", "plug_in_hybrid_per_month"]],
        "fact_toyota_history": history[["year", "powertrain", "market", "units"]],
        "fact_cpower": demand.assign(horizon=horizon(demand))[
            ["month", "maker", "region", "product", "horizon", "volume_scenario", "electrification_scenario", "units"]],
        "fact_tanks_last_12m": tanks_now,
        "fact_drivers": cpower.change_drivers(demand, data["tanks_now"])[
            ["maker", "region", "product", "production_effect", "electrification_effect"]],
        # Sliders of the "what if" page. They are linked to no other table
        "what_if_production": pd.DataFrame({"production_change": range(-40, 21, 5)}),
        "what_if_electric": pd.DataFrame({"extra_points": range(0, 31)}),
        "fact_h2power": pd.read_csv(H2POWER_FILE),
        "fact_h2_trucks": trucks.rename_axis("year").stack().round().astype(int).rename_axis(
            ["year", "scenario"]).rename("trucks").reset_index(),
        "account_points": pd.DataFrame(points, columns=["maker", "number", "fact", "question"]),
        "account_notes": pd.DataFrame(notes, columns=["maker", "number", "note"]),
        # Other column names than in dim_: "All" is not a carmaker, so this table must not be linked
        "known_events": data["breaks"].add_prefix("event_"),
        "model_scores": scores.assign(chosen=scores["chosen"].map({True: "yes", False: "no"}),
                                      error_12_months=scores["error_12_months_pct"] / 100)[
            ["block", "model", "error_12_months", "chosen"]],
        "key_measures": pd.DataFrame({"note": ["This table only holds the measures of the report."]}),
    }


def write_workbook(tables: dict[str, pd.DataFrame], path) -> None:
    """One sheet and one named Excel table for each table."""
    book = Workbook()
    book.remove(book.active)
    for name, table in tables.items():
        sheet = book.create_sheet(name)
        sheet.append(list(table.columns))
        for row in table.astype(object).where(table.notna(), None).itertuples(index=False):
            sheet.append([value.to_pydatetime() if isinstance(value, pd.Timestamp) else value for value in row])
        for number, column in enumerate(table, 1):
            letter = get_column_letter(number)
            sheet.column_dimensions[letter].width = 16
            if pd.api.types.is_datetime64_any_dtype(table[column]):
                for cell in sheet[letter][1:]:
                    cell.number_format = "yyyy-mm-dd"
        shape = Table(displayName=name, ref=f"A1:{get_column_letter(table.shape[1])}{len(table) + 1}")
        shape.tableStyleInfo = TableStyleInfo(name="TableStyleLight1", showRowStripes=False)
        sheet.add_table(shape)
        sheet.freeze_panes = "A2"
    path.parent.mkdir(parents=True, exist_ok=True)
    book.save(path)


def check_values(tables: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Values that the measures must give, calculated here without Power BI."""
    volumes, forecasts = tables["fact_volumes"], tables["fact_forecasts"]
    last = volumes["month"].max()
    year = volumes[volumes["month"] > last - pd.DateOffset(months=12)]
    before = volumes[(volumes["month"] <= last - pd.DateOffset(months=12))
                     & (volumes["month"] > last - pd.DateOffset(months=24))]
    mix = tables["fact_powertrain_mix"].query("period == 'Latest period'").groupby("maker")[
        ["without_tank_per_month", "sales_per_month"]].sum()
    tanks = tables["fact_cpower"].query("horizon == 'Year 1' and volume_scenario == 'central' "
                                        "and electrification_scenario == 'central'")
    tanks = tanks.pivot_table(index="maker", columns="product", values="units", aggfunc="sum")

    effects = tables["fact_drivers"].query("product == 'Fuel tank'").groupby("maker")[
        ["production_effect", "electrification_effect"]].sum()

    def total(table: pd.DataFrame, indicator: str) -> pd.Series:
        return table[table["indicator"] == indicator].groupby("maker")["units"].sum()

    production = total(year, "production")
    ahead = forecasts.query("indicator == 'production' and horizon == 'Year 1'").groupby("maker")["central"].sum()
    return pd.DataFrame({
        "Production 12m": production,
        "Production change": production / total(before, "production") - 1,
        "Sales in Japan 12m": total(year, "sales"),
        "Export share": export_share(load_volumes()).iloc[-1] / 100,
        "Without fuel tank": mix["without_tank_per_month"] / mix["sales_per_month"],
        "Forecast next 12m": ahead,
        "Fuel tanks next 12m": tanks["Fuel tank"],
        "Pressurised tanks next 12m": tanks["Pressurised fuel tank"],
        "Effect of production": effects["production_effect"],
        "Effect of electric cars": effects["electrification_effect"],
    }).loc[MAKERS]


def write_check_page(values: pd.DataFrame, last: pd.Timestamp) -> str:
    percents = {"Production change", "Export share", "Without fuel tank"}
    rows = [[maker, *(f"{value:.1%}" if name in percents else f"{value:,.0f}" for name, value in row.items())]
            for maker, row in values.iterrows()]
    return (f"# Check values\n\n*Data to {last:%B %Y}. Written by [src/powerbi.py](../src/powerbi.py), without Power BI.*\n\n"
            "Run [measures.dax](measures.dax) in the DAX query view: the result must be the same as this table.\n\n"
            + accounts.md_table(["Maker", *values.columns], rows) + "\n")


def main() -> None:
    tables = build_tables()
    write_workbook(tables, POWERBI_FILE)
    page = write_check_page(check_values(tables), tables["fact_volumes"]["month"].max())
    POWERBI_CHECK_FILE.write_text(page, encoding="utf-8", newline="\n")
    print(f"{DASHBOARD_DIR.name}/{POWERBI_FILE.name}: {len(tables)} tables")
    if POWERTRAIN_FILE.exists():
        local = load_powertrain()[["month", "maker", "powertrain", "units"]]
        names = pd.read_csv(REFERENCE_DIR / "powertrains.csv")[["powertrain", "powertrain_name", "sort_order"]]
        write_workbook({"fact_registrations_jada": local,
                        "dim_powertrain": names[names["powertrain"].isin(local["powertrain"])]}, POWERBI_JADA_FILE)
        print(f"{POWERBI_JADA_FILE.name}: JADA data, for this computer only")


if __name__ == "__main__":
    main()
