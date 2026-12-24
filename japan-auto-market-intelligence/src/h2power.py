"""H2-Power module: how many hydrogen tanks could Japan need?

    python src/h2power.py

Hydrogen sells in dozens of vehicles a month: there is nothing for machine
learning to learn. We use the Bass model, which describes how a new product
spreads, with the speed of an older technology: the Toyota hybrids in Japan.

These are SCENARIOS, not forecasts. The assumptions can be edited in
data/reference/h2power_assumptions.csv.
"""

import re

import numpy as np
import pandas as pd
from scipy.optimize import curve_fit

from build import save
from collect_toyota import _month_columns
from config import ELECTRIFIED_HISTORY_FILE, H2POWER_ASSUMPTIONS_FILE, H2POWER_FILE, HYBRID_HISTORY_FILE, RAW_DIR
from config import TOYOTA_HISTORY_EDITION
from download import source_name
from powertrain_mix import latest_file
from tidy import edition_month, to_units

SCENARIOS = ["low", "central", "high"]
# After 2019, many hybrids replace an older hybrid, which the Bass model ignores.
FIT_UNTIL = 2019


def load_assumptions() -> pd.Series:
    table = pd.read_csv(H2POWER_ASSUMPTIONS_FILE)
    if not table["type"].isin(["fact", "assumption"]).all() or table[["explanation", "source"]].isna().any(axis=None):
        raise ValueError("Each line of h2power_assumptions.csv needs a type, an explanation and a source.")
    return table.set_index("parameter")["value"].astype(float)


# --- History ----------------------------------------------------------------
def _electrified_sheet(path) -> pd.DataFrame:
    sheets = pd.read_excel(path, sheet_name=None, header=None, engine="calamine")
    return next(sheet for name, sheet in sheets.items() if "lectrified" in name)


def _rows_of(sheet: pd.DataFrame, powertrain: str) -> dict[str, int]:
    """Rows of sales in Japan and abroad for 'HEV' or 'FCEV'."""
    labels = [re.sub(r"\s", "", "".join(str(cell) for cell in sheet.iloc[row, :4] if isinstance(cell, str)))
              for row in range(len(sheet))]
    title = labels.index(powertrain)
    return {market: next(row for row in range(title, title + 9) if word in labels[row])
            for market, word in (("Japan", "SalesinsideofJapan"), ("Abroad", "SalesoutsideofJapan"))}


def load_history() -> pd.DataFrame:
    """Toyota sales of hybrid and hydrogen cars, by calendar year."""
    hybrid = pd.read_csv(HYBRID_HISTORY_FILE)
    rows = [("HEV", "Japan", row.year, row.units, row.source) for row in hybrid.itertuples()]
    paths = {"old": RAW_DIR / "toyota" / f"toyota_{TOYOTA_HISTORY_EDITION}.xls", "new": latest_file("toyota")}
    for age, path in paths.items():
        sheet = _electrified_sheet(path)
        years = {int(float(cell)): column for column, cell in enumerate(sheet.iloc[2])
                 if re.fullmatch(r"20\d\d(\.0)?", str(cell))}
        # The old file is used until 2023, the new one after
        years = {year: column for year, column in years.items()
                 if (2009 <= year <= 2023 if age == "old" else year > 2023)}
        for powertrain in ("HEV", "FCEV"):
            for market, row in _rows_of(sheet, powertrain).items():
                rows += [(powertrain, market, year, to_units(sheet.iat[row, column]), source_name(path))
                         for year, column in years.items()]
    table = pd.DataFrame(rows, columns=["powertrain", "market", "year", "units", "source"])
    return table[table["units"] > 0].sort_values(["powertrain", "market", "year"]).reset_index(drop=True)


def recent_hydrogen_cars() -> int:
    """Hydrogen cars sold by Toyota in Japan over the last 12 months."""
    path = latest_file("toyota")
    sheet = _electrified_sheet(path)
    columns = _month_columns(sheet, edition_month(path.stem.split("_")[1]))
    row = _rows_of(sheet, "FCEV")["Japan"]
    return sum(to_units(sheet.iat[row, columns[month]]) for month in sorted(columns)[-12:])


# --- Bass model -------------------------------------------------------------
def adopted(age, p: float, q: float):
    """Share of the final market reached after `age` years.

    p: innovation, people who buy on their own.
    q: imitation, people who buy because others did.
    """
    speed = np.exp(-(p + q) * np.asarray(age, dtype=float))
    return (1 - speed) / (1 + q / p * speed)


def yearly_sales(age, p, q, market):
    return market * (adopted(age, p, q) - adopted(np.asarray(age) - 1, p, q))


def fit_bass(units: pd.Series) -> dict[str, float]:
    """Find p, q and the market size from yearly sales, first year = age 1."""
    millions = units.to_numpy(dtype=float) / 1e6
    age = np.arange(1, len(millions) + 1)
    (p, q, market), _ = curve_fit(yearly_sales, age, millions, p0=[0.001, 0.3, 10],
                                  bounds=([1e-7, 0.01, 0.01], [0.1, 1.5, 300]), max_nfev=50_000)
    error = ((millions - yearly_sales(age, p, q, market)) ** 2).sum()
    return {"p": p, "q": q, "market": market * 1e6, "r2": 1 - error / ((millions - millions.mean()) ** 2).sum()}


def hybrid_sales(history: pd.DataFrame, until: int = FIT_UNTIL) -> pd.Series:
    """From 1998: the Prius was launched in December 1997, so 1997 is not a full year."""
    table = history.query("powertrain == 'HEV' and market == 'Japan' and 1998 <= year <= @until")
    return table.set_index("year")["units"]


# --- Scenarios --------------------------------------------------------------
def truck_fleet(assumptions: pd.Series, bass: dict, scenario: str) -> pd.Series:
    """Hydrogen trucks put on the road in Japan since the launch, by year.

    The curve starts from the trucks of today, has the shape of the hybrids and
    passes through one point that depends on the scenario.
    """
    start, target_year = int(assumptions["trucks_today_year"]), int(assumptions["truck_target_year"])
    point = {"low": (target_year, assumptions["truck_target"] * assumptions["past_achievement"]),
             "central": (target_year + int(assumptions["central_delay_years"]), assumptions["truck_target"]),
             "high": (target_year, assumptions["truck_target"])}[scenario]
    years = np.arange(start, int(assumptions["last_year"]) + 1)

    def share(year):
        return adopted(year - assumptions["truck_launch_year"] + 1, bass["p"], bass["q"])

    progress = (share(years) - share(start)) / (share(point[0]) - share(start))
    today = assumptions["trucks_today"]
    return pd.Series(today + (point[1] - today) * progress, index=years)


def car_sales(history: pd.DataFrame, recent: int, years, scenario: str) -> pd.Series:
    """Toyota hydrogen cars sold in Japan. The Bass model does not fit them."""
    past = history.query("powertrain == 'FCEV' and market == 'Japan'").set_index("year")["units"]
    years = np.asarray(years)
    first, last = years[0] - 1, years[-1]
    if scenario == "central":  # stays at the level of the last 12 months
        values = np.full(len(years), float(recent))
    elif scenario == "high":  # returns step by step to the record year
        values = recent + (past.max() - recent) * (years - first) / (last - first)
    else:  # keeps falling at the average pace of the last three years
        pace = (past.iloc[-1] / past.iloc[-4]) ** (1 / 3)
        values = recent * min(pace, 1) ** (years - first)
    return pd.Series(values, index=years)


def build_demand(history: pd.DataFrame, assumptions: pd.Series, recent_cars: int) -> pd.DataFrame:
    """Vehicles and tanks by year, type of vehicle and scenario."""
    bass = fit_bass(hybrid_sales(history))
    parts = []
    for scenario in SCENARIOS:
        trucks = truck_fleet(assumptions, bass, scenario).diff().dropna()
        vehicles = {"light truck": trucks * (1 - assumptions["heavy_share"]),
                    "heavy truck": trucks * assumptions["heavy_share"],
                    "Toyota car": car_sales(history, recent_cars, trucks.index, scenario)}
        tanks = {"light truck": "tanks_per_light_truck", "heavy truck": "tanks_per_heavy_truck",
                 "Toyota car": "tanks_per_car"}
        for name, units in vehicles.items():
            parts.append(pd.DataFrame({"year": units.index, "vehicle_type": name, "scenario": scenario,
                                       "vehicles": units.to_numpy(),
                                       "hydrogen_tanks": units.to_numpy() * assumptions[tanks[name]]}))
    return pd.concat(parts, ignore_index=True).round().astype({"vehicles": int, "hydrogen_tanks": int})


def sensitivity(history: pd.DataFrame, assumptions: pd.Series) -> pd.DataFrame:
    """Does the result depend on the years used to fit the hybrids?"""
    rows = []
    for until in (2015, 2019, 2022, 2025):
        bass = fit_bass(hybrid_sales(history, until))
        fleet = truck_fleet(assumptions, bass, "central")
        rows.append({"hybrid_years": f"1998-{until}", **bass, "central_trucks_2030": round(fleet[2030])})
    return pd.DataFrame(rows).set_index("hybrid_years")


def check_on_the_past(history: pd.DataFrame, horizon: int = 5) -> pd.DataFrame:
    """What would the Bass model have said about the hybrids, at that time?"""
    sales = hybrid_sales(history)
    rows = []
    for until in (2006, 2008, 2010, 2012, 2014):
        known = sales.loc[:until]
        bass = fit_bass(known)
        ages = np.arange(len(known) + 1, len(known) + horizon + 1)
        predicted = yearly_sales(ages, bass["p"], bass["q"], bass["market"]).sum()
        real = sales.loc[until + 1:until + horizon].sum()
        rows.append({"known_until": until, "predicted_next_5_years": round(predicted), "real": real,
                     "predicted_vs_real": round(predicted / real, 2)})
    return pd.DataFrame(rows).set_index("known_until")


def main() -> None:
    assumptions = load_assumptions()
    history = load_history()
    save(history, ELECTRIFIED_HISTORY_FILE)
    table = build_demand(history, assumptions, recent_hydrogen_cars())
    save(table, H2POWER_FILE)
    print("Hydrogen tanks needed in Japan, by year:")
    print(table.pivot_table(index="year", columns="scenario", values="hydrogen_tanks", aggfunc="sum")[SCENARIOS])
    print("\nSensitivity:")
    print(sensitivity(history, assumptions).round(5))


if __name__ == "__main__":
    main()
