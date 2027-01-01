"""C-Power module: how many fuel tanks will the three carmakers need?

    python src/cpower.py

demand = vehicles built x share of cars that need the part x parts per car

Vehicles come from the forecasts, shares from the carmakers, and everything
else from data/reference/cpower_assumptions.csv, which can be edited.
The result is the demand of the carmakers, not the sales of one supplier.
"""

import pandas as pd

import powertrain_mix
from analysis import load_powertrain, load_volumes, monthly
from build import save
from config import CPOWER_ASSUMPTIONS_FILE, CPOWER_DRIVERS_FILE, CPOWER_FILE, FORECASTS_FILE, JAPAN, MAKERS, MIX_FILE
from config import POWERTRAIN_FILE, PRODUCTION_REGIONS, REST, SCR_FILE

TANK, PRESSURISED, SCR = "Fuel tank", "Pressurised fuel tank", "SCR system"
PACES = ["stable", "central", "fast"]
VOLUMES = {"low": "low_scenario", "central": "central", "high": "high_scenario"}


def load_assumptions() -> pd.Series:
    table = pd.read_csv(CPOWER_ASSUMPTIONS_FILE)
    if not table["type"].isin(["fact", "assumption"]).all() or table["explanation"].isna().any():
        raise ValueError("Each line of cpower_assumptions.csv needs a type (fact or assumption) and an explanation.")
    return table.set_index("parameter")["value"].astype(float)


def market_shares(mix: pd.DataFrame, assumptions: pd.Series) -> pd.DataFrame:
    """Share of cars without tank and of plug-in hybrids, by maker and market.

    Columns: share of today (0 to 1) and points gained in one year. A share that
    falls is kept at its level of today: we do not extend the fall.
    """
    wide = mix.set_index(["maker", "market", "period"])[["without_tank", "plug_in_hybrid", "sales"]]
    shares = wide[["without_tank", "plug_in_hybrid"]].div(wide["sales"], axis=0)
    recent, before = (shares.xs(period, level="period") for period in ("recent", "year_before"))
    result = pd.concat({"today": recent, "gain": (recent - before).clip(lower=0)}, axis=1)
    # Nissan publishes nothing for the rest of the world
    result.loc[("Nissan", REST), :] = 0.0
    result.loc[("Nissan", REST), ("today", "without_tank")] = assumptions["nissan_rest_of_world_without_tank"]
    return result


def plant_shares(shares: pd.DataFrame, volumes: pd.DataFrame) -> pd.DataFrame:
    """Same shares, for the cars built in each region.

    ASSUMPTION: a plant builds the mix of the market where its cars are sold.
    Plants in Japan export a large part of their cars, so they follow a mix of
    Japan and of the markets abroad, weighted by the exports of the last year.
    """
    exports = monthly(volumes, "exports", ["maker", "region"]).iloc[-12:].sum()
    built = monthly(volumes, "production", "maker", JAPAN).iloc[-12:].sum()
    result = shares.copy()
    for maker in MAKERS:
        weights = exports[maker] / built[maker]
        abroad = shares.loc[maker].loc[weights.index].mul(weights, axis=0).sum()
        result.loc[(maker, JAPAN), :] = (shares.loc[(maker, JAPAN)] * (1 - weights.sum()) + abroad).to_numpy()
    return result


def demand(vehicles: pd.Series, share: pd.Series, months_ahead: pd.Series | int, pace: float,
           assumptions: pd.Series) -> dict[str, pd.Series]:
    """Tanks needed for a number of vehicles. `share` has "today" and "gain"."""
    years = months_ahead / 12
    without_tank = (share["today", "without_tank"] + pace * years * share["gain", "without_tank"]).clip(upper=1)
    plug_in = (share["today", "plug_in_hybrid"] + pace * years * share["gain", "plug_in_hybrid"])
    plug_in = plug_in.clip(upper=1 - without_tank)
    standard = 1 - without_tank - plug_in
    return {TANK: vehicles * standard * assumptions["fuel_tank_per_petrol"],
            PRESSURISED: vehicles * plug_in * assumptions["pressurised_tank_per_PHEV"]}


def check_assumptions(assumptions: pd.Series) -> None:
    """Petrol, diesel and hybrid cars cannot be told apart by market."""
    if assumptions[["fuel_tank_per_petrol", "fuel_tank_per_diesel", "fuel_tank_per_HEV"]].nunique() != 1:
        raise ValueError("Petrol, diesel and hybrid cars must have the same number of tanks: their split by market "
                         "is not published for every carmaker.")


def build_demand(forecasts: pd.DataFrame, volumes: pd.DataFrame, mix: pd.DataFrame,
                 assumptions: pd.Series) -> pd.DataFrame:
    """Demand by month for each product, volume scenario and pace of electrification."""
    check_assumptions(assumptions)
    shares = plant_shares(market_shares(mix, assumptions), volumes)
    table = forecasts[forecasts["indicator"] == "production"].reset_index(drop=True)
    share = shares.loc[pd.MultiIndex.from_frame(table[["maker", "region"]])].reset_index(drop=True)
    last = table["last_known_month"]
    ahead = (table["month"].dt.year - last.dt.year) * 12 + table["month"].dt.month - last.dt.month
    parts = []
    for volume, column in VOLUMES.items():
        for pace in PACES:
            units = demand(table[column].astype(float), share, ahead, assumptions[f"pace_{pace}"], assumptions)
            for product, values in units.items():
                parts.append(table[["last_known_month", "maker", "region", "month"]].assign(
                    product=product, volume_scenario=volume, electrification_scenario=pace,
                    units=values.round().astype(int)))
    return pd.concat(parts, ignore_index=True)


def last_year_demand(volumes: pd.DataFrame, mix: pd.DataFrame, assumptions: pd.Series) -> pd.DataFrame:
    """Estimate for the last 12 months, at the mix of today."""
    shares = plant_shares(market_shares(mix, assumptions), volumes)
    built = monthly(volumes, "production", ["maker", "region"]).iloc[-12:].sum()
    built = built.reindex(pd.MultiIndex.from_product([MAKERS, PRODUCTION_REGIONS], names=["maker", "region"]))
    units = demand(built, shares.loc[built.index], 0, 0.0, assumptions)
    return pd.DataFrame({"vehicles": built, **units}).round().astype(int)


def change_drivers(demand: pd.DataFrame, last_year: pd.DataFrame) -> pd.DataFrame:
    """Why the demand changes over the next 12 months: fewer cars, or more electric cars?

    production effect      = demand if the share of electric cars stayed the same - last 12 months
    electrification effect = demand of the central scenario - demand if the share stayed the same

    The two effects add up to the whole change. The last 12 months are estimated at the mix of
    today, so the electrification of the past year is not counted.
    """
    keys = ["product", "maker", "region"]
    year = demand[(demand["month"] <= demand["last_known_month"] + pd.DateOffset(months=12))
                  & (demand["volume_scenario"] == "central")]
    units = year.pivot_table(index=keys, columns="electrification_scenario", values="units", aggfunc="sum")
    last = last_year.drop(columns="vehicles", errors="ignore").rename_axis(columns="product").stack()
    last = last.reorder_levels(keys).reindex(units.index)
    return pd.DataFrame({"last_12m": last, "production_effect": units["stable"] - last,
                         "electrification_effect": units["central"] - units["stable"],
                         "next_12m": units["central"]}).astype(int).reset_index()


def years_until_fall(volumes: pd.DataFrame, mix: pd.DataFrame, assumptions: pd.Series, fall: float = 0.10,
                     regions: list[str] = PRODUCTION_REGIONS, last: int = 30) -> pd.DataFrame:
    """Years before the demand falls by 10% because of electric cars alone.

    A simple extension, not a forecast: the number of vehicles and the pace of
    electrification stay the same every year. Empty when it takes over 30 years.
    """
    shares = plant_shares(market_shares(mix, assumptions), volumes)
    built = monthly(volumes, "production", ["maker", "region"]).iloc[-12:].sum()
    built = built.reindex(pd.MultiIndex.from_product([MAKERS, regions], names=["maker", "region"]))
    result = {}
    for pace in ("central", "fast"):
        by_year = [demand(built, shares.loc[built.index], 12 * year, assumptions[f"pace_{pace}"], assumptions)
                   for year in range(last + 1)]
        for name, products in (("standard tanks", [TANK]), ("all tanks", [TANK, PRESSURISED])):
            total = pd.Series([sum(units[product].sum() for product in products) for units in by_year])
            below = total[total <= total[0] * (1 - fall)]
            result[(name, pace)] = below.index[0] if len(below) else float("nan")
    return pd.Series(result).unstack()


def check_with_sales(volumes: pd.DataFrame, mix: pd.DataFrame, assumptions: pd.Series) -> pd.DataFrame:
    """Compare our number of cars without tank with the published sales.

    Same months for both. They should be close: cars are sold soon after they
    are built. A large gap would reveal a wrong share.
    """
    shares = plant_shares(market_shares(mix, assumptions), volumes)["today"]
    production = monthly(volumes, "production", ["maker", "region"])
    rows = []
    for maker in MAKERS:
        recent = mix[(mix["maker"] == maker) & (mix["period"] == "recent")].drop_duplicates("detail")
        months = pd.date_range(recent["start"].max(), recent["end"].max(), freq="MS")
        # Nissan in China is published from January: only the months of the others are kept
        length = recent.apply(lambda row: len(pd.date_range(row["start"], row["end"], freq="MS")), axis=1)
        for column in ("without_tank", "plug_in_hybrid"):
            built = (production.loc[months, maker].sum() * shares.loc[maker, column]).sum()
            sold = (recent[column] / length * len(months)).sum()
            rows.append({"maker": maker, "type": column, "estimated_built": round(built), "published_sold": round(sold)})
    table = pd.DataFrame(rows)
    table["gap_pct_of_production"] = [
        round(100 * (row.estimated_built - row.published_sold)
              / production.loc[months, row.maker].sum().sum(), 2) for row in table.itertuples()]
    return table


def scr_japan(forecasts: pd.DataFrame, volumes: pd.DataFrame, assumptions: pd.Series) -> pd.DataFrame:
    """SCR systems for diesel passenger cars sold in Japan (JADA data, local file)."""
    registrations = load_powertrain()
    diesel = registrations[registrations["powertrain"] == "diesel"]
    diesel = diesel.pivot_table(index="month", columns="maker", values="units", aggfunc="sum")[MAKERS]
    sales = monthly(volumes, "sales", "maker")
    months = sales.index[-12:]
    share = diesel.loc[months].sum() / sales.loc[months].sum()
    table = forecasts[forecasts["indicator"] == "sales"][["last_known_month", "maker", "region", "month", "central"]]
    units = table["central"] * table["maker"].map(share) * assumptions["scr_per_diesel"]
    return table.drop(columns="central").assign(product=SCR, units=units.round().astype(int))


def main() -> None:
    assumptions = load_assumptions()
    volumes = load_volumes()
    forecasts = pd.read_csv(FORECASTS_FILE, parse_dates=["last_known_month", "month"])
    mix = powertrain_mix.collect()
    if not mix["end"][mix["period"] == "recent"].eq(volumes["month"].max()).all():
        raise SystemExit("The files of the carmakers do not stop at the same month: run python src/update.py.")
    save(mix, MIX_FILE)
    table = build_demand(forecasts, volumes, mix, assumptions)
    save(table, CPOWER_FILE)
    drivers = change_drivers(table, last_year_demand(volumes, mix, assumptions))
    save(drivers, CPOWER_DRIVERS_FILE)

    year = table[table["month"] <= table["last_known_month"] + pd.DateOffset(months=12)]
    print("Tanks needed over the next 12 months (central volumes):")
    print(year[year["volume_scenario"] == "central"].pivot_table(
        index=["product", "maker"], columns="electrification_scenario", values="units", aggfunc="sum")[PACES])
    print("\nWhy the demand changes (central scenario):")
    print(drivers.groupby(["product", "maker"])[["last_12m", "production_effect", "electrification_effect", "next_12m"]].sum())
    print("\nCheck against published sales:")
    print(check_with_sales(volumes, mix, assumptions).to_string(index=False))
    if POWERTRAIN_FILE.exists():
        save(scr_japan(forecasts, volumes, assumptions), SCR_FILE)
        print(f"\nSCR systems in Japan: {SCR_FILE.name} (not in Git)")


if __name__ == "__main__":
    main()
