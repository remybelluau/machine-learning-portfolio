"""Eight summers around Obon, then ten years of demand. Hourly files of TEPCO and ERA5 weather, April 2016 to January 2024.

    python src/history.py       # after src/tepco_hourly.py and src/collect_observed.py --history

Question: on the days around Obon, is the demand lower than on an ordinary day with the same weather?
"Ordinary" is learned on July to 20 September WITHOUT 6 to 20 August, then applied to 6 to 20 August. The same is done
around New Year. The calendar is the one of the demand model (`days.is_off`), so the gap is exactly what that calendar misses.
All of this ends before the first day used by the demand models: nothing comes from the scored year.

Rules written before seeing any result:
- a period is "clearly lower" if the 95% interval of its average gap, one value per year, is below zero;
- the calendar of the model changes only if the period is clearly lower AND the correction, learned on the other years,
  reduces the error of the year left out.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

import tepco_hourly
from days import is_off
from features import PEOPLE, needs

PROJECT = Path(__file__).resolve().parents[1]
OUT = PROJECT / "data" / "processed"
# Break: (days around it, dates tested). The dates tested are never used to learn what an ordinary day is.
BREAKS = {"Obon": (("07-01", "09-20"), ("08-06", "08-20")), "New Year": (("12-01", "02-10"), ("12-24", "01-08"))}
PERIODS = {
    "Obon": {"6 to 9 August": ("08-06", "08-09"), "10 to 12 August": ("08-10", "08-12"), "13 to 16 August": ("08-13", "08-16"),
             "17 to 20 August": ("08-17", "08-20")},
    "New Year": {"24 to 26 December": ("12-24", "12-26"), "27 and 28 December": ("12-27", "12-28"),
                 "29 December to 3 January": ("12-29", "01-03"), "4 to 8 January": ("01-04", "01-08")},
}


def past_weather() -> pd.DataFrame:
    """ERA5, average of the eight places weighted by population, one row per hour."""
    files = sorted((PROJECT / "data" / "raw" / "observed").glob("era5_20*.csv"))
    table = pd.concat([pd.read_csv(path) for path in files])
    weights = table["point"].map(PEOPLE) / sum(PEOPLE.values())
    names = ["temperature_2m", "relative_humidity_2m"]
    hourly = table[names].mul(weights, axis=0).groupby(table["time"]).sum(min_count=len(PEOPLE))
    hourly.index = pd.to_datetime(hourly.index)
    if hourly.isna().any().any():
        raise ValueError("Some past weather is missing.")
    return hourly


def daily_table(demand: pd.Series, weather: pd.DataFrame) -> pd.DataFrame:
    """One row per day: average demand and what an ordinary day depends on."""
    hourly = weather.reindex(demand.index)
    hourly["heating"], hourly["cooling"] = needs(hourly["temperature_2m"])
    hourly["humid"] = hourly["cooling"] * hourly["relative_humidity_2m"] / 100
    day = demand.index.normalize()
    table = hourly.groupby(day).mean()
    table["demand"] = demand.groupby(day).mean()
    table["cooling_before"] = table["cooling"].shift(1)
    table["heating_before"] = table["heating"].shift(1)
    table["off"] = [is_off(d) for d in table.index]
    return table.dropna()


def design(table: pd.DataFrame, group: np.ndarray) -> np.ndarray:
    """Summer or winter, weather, season and type of day. A day off from Monday to Friday has its own level."""
    index, off = table.index, table["off"].to_numpy()
    columns = [(group == number).astype(float) for number in sorted(set(group))]
    columns += [table[name] for name in ("cooling", "cooling_before", "humid", "heating", "heating_before")]
    columns += [((index.day_of_week == number) & ~off).astype(float) for number in (0, 1, 3, 4)]  # against Wednesday
    columns += [(index.day_of_week == 5).astype(float), (index.day_of_week == 6).astype(float),
                (off & (index.day_of_week < 5)).astype(float)]
    columns += [position(index, group) / 50]
    return np.column_stack(columns)


def position(index: pd.DatetimeIndex, group: np.ndarray) -> np.ndarray:
    """Days since 1 January of the year in which the summer or the winter starts."""
    return (index - pd.to_datetime([f"{number}-01-01" for number in group])).days.to_numpy()


def gaps(table: pd.DataFrame, break_name: str) -> pd.DataFrame:
    """Real demand against an ordinary day, in %, around one break. The dates of the break are not used to learn."""
    around, inside = BREAKS[break_name]
    group = (table.index - pd.DateOffset(months=3)).year.to_numpy()  # a winter belongs to the year in which it starts
    dates = table.index.strftime("%m-%d")
    chosen, tested = between(dates, *around), between(dates, *inside)
    part, group, tested = table[chosen], group[chosen], tested[chosen]
    x = design(part, group)
    result = part[["off"]].assign(year=group, date=dates[chosen], learned=~tested)
    for name in [column for column in part if str(column).startswith("demand")]:
        y = np.log(part[name].to_numpy())
        weights = np.linalg.lstsq(x[~tested], y[~tested], rcond=None)[0]
        result[name.replace("demand", "gap")] = (np.exp(y - x @ weights) - 1) * 100
    return result


def between(dates, first: str, last: str) -> np.ndarray:
    """Month and day only. From December to January, `first` is after `last`."""
    dates = np.asarray(dates)
    return (dates >= first) & (dates <= last) if first <= last else (dates >= first) | (dates <= last)


def by_period(result: pd.DataFrame, periods: dict) -> pd.DataFrame:
    """Average gap of each period. One value per year, because the days of one summer resemble each other."""
    rows = []
    for name, (first, last) in periods.items():
        inside = result[between(result["date"], first, last)]
        for kind, days in (("working", inside[~inside["off"]]), ("off", inside[inside["off"]])):
            years = days.groupby("year")["gap"].mean()
            if len(years) < 3:
                continue
            low, high = stats.t.interval(0.95, len(years) - 1, years.mean(), stats.sem(years))
            rows.append({"period": name, "days": kind, "years": len(years), "number_of_days": len(days),
                         "gap_pct": years.mean(), "low_95": low, "high_95": high, "years_below_zero": int((years < 0).sum())})
    return pd.DataFrame(rows)


def effect_of_dates(result: pd.DataFrame) -> pd.DataFrame:
    """Expected gap of each date, for a working day and for a day off. The dates just before and after count for half."""
    tested = result[~result["learned"]]
    order = {date: number for number, date in enumerate(tested.drop_duplicates("date")["date"])}
    rows = []
    for date, number in order.items():
        distance = (tested["date"].map(order) - number).abs()
        for off in (False, True):
            weight = distance.map({0: 1.0, 1: 0.5}).fillna(0) * (tested["off"] == off)
            value = (weight * tested["gap"]).sum() / weight.sum() if weight.sum() else 0.0
            rows.append({"date": date, "off": off, "gap_pct": value, "days_used": int((weight > 0).sum())})
    return pd.DataFrame(rows)


def expected(result: pd.DataFrame, effects: pd.DataFrame) -> np.ndarray:
    keys = pd.MultiIndex.from_arrays([result["date"], result["off"]])
    return effects.set_index(["date", "off"])["gap_pct"].reindex(keys).fillna(0).to_numpy()


def leave_one_out(result: pd.DataFrame) -> pd.DataFrame:
    """Average size of the gap in each year, before and after a correction learned on the other years only."""
    rows = []
    for year, days in result[~result["learned"]].groupby("year"):
        left = (1 + days["gap"] / 100) / (1 + expected(days, effect_of_dates(result[result["year"] != year])) / 100) - 1
        rows.append({"year": year, "days": len(days), "before_pct": days["gap"].abs().mean(), "after_pct": left.abs().mean() * 100})
    return pd.DataFrame(rows)


def simple_check(demand: pd.Series, weather: pd.DataFrame) -> pd.DataFrame:
    """The same question without any regression: each working day against the five ordinary working days of the same
    summer with the closest temperature. The end of July, when nothing should happen, serves as a control."""
    day = demand.index.normalize()
    table = pd.DataFrame({"demand": demand.groupby(day).mean(),
                          "warm": weather["temperature_2m"].reindex(demand.index).groupby(day).mean()})
    table["before"] = table["warm"].shift(1)
    table = table[[not is_off(d) for d in table.index]]
    table["date"] = table.index.strftime("%m-%d")
    table = table[between(table["date"], *BREAKS["Obon"][0])]
    rows = []
    for name, (first, last) in {"21 to 31 July (control)": ("07-21", "07-31"), **PERIODS["Obon"]}.items():
        years = []
        for _, summer in table.groupby(table.index.year):
            tested = between(summer["date"], first, last)
            ordinary = summer[~tested & ~between(summer["date"], *BREAKS["Obon"][1])]
            gap = []
            for d in summer[tested].itertuples():
                far = (ordinary["warm"] - d.warm).abs() + (ordinary["before"] - d.before).abs() / 2
                gap.append(d.demand / ordinary.loc[far.nsmallest(5).index, "demand"].mean() - 1)
            if gap:
                years.append(np.mean(gap) * 100)
        if years:
            rows.append({"period": name, "years": len(years), "gap_pct": np.mean(years), "years_below_zero": sum(g < 0 for g in years)})
    return pd.DataFrame(rows)


def ten_years(demand: pd.Series, weather: pd.DataFrame) -> pd.DataFrame:
    """One row per financial year (April to March): level, summer and winter peaks, weather of the same season."""
    year = (demand.index - pd.DateOffset(months=3)).year
    winter = demand.index.month.isin([12, 1, 2])
    summer = demand.index.month.isin([7, 8, 9])
    temperature = weather["temperature_2m"].reindex(demand.index)
    table = pd.DataFrame({"hours": demand.groupby(year).size(), "average_mw": demand.groupby(year).mean()})
    for name, season, months in (("summer", summer, (92,)), ("winter", winter, (90, 91))):
        part = demand[season]
        table[f"{name}_peak_mw"] = part.groupby(year[season]).max()
        table[f"{name}_peak_hour"] = part.groupby(year[season]).idxmax()
        table[f"{name}_temperature"] = temperature[season].groupby(year[season]).mean()
        days = part.groupby(year[season]).size() / 24
        table.loc[~days.isin(months), [f"{name}_peak_mw", f"{name}_peak_hour", f"{name}_temperature"]] = None  # incomplete
    table.loc[table["hours"] < 8760, "average_mw"] = np.nan
    return table


def day_shape(demand: pd.Series, solar: pd.Series) -> pd.DataFrame:
    """Working days of April and May, when there is little heating or cooling: demand and demand minus solar, by hour."""
    keep = demand.index.month.isin([4, 5])
    ordinary = np.array([not is_off(day) for day in demand.index[keep].normalize()])
    part = pd.DataFrame({"demand": demand[keep], "without_solar": (demand - solar)[keep]})[ordinary]
    return part.groupby([part.index.year.rename("year"), part.index.hour.rename("hour")]).mean().reset_index()


def main() -> int:
    demand, solar, weather = tepco_hourly.load(), tepco_hourly.load(column="solar"), past_weather()
    table = daily_table(demand, weather)
    periods, checks, effects, days = [], [], [], []
    for name in BREAKS:
        result = gaps(table, name)
        print(f"{name}: average gap on the ordinary days used to learn {result.loc[result['learned'], 'gap'].abs().mean():.2f}%")
        days.append(result[~result["learned"]].assign(break_name=name).drop(columns="learned"))
        periods.append(by_period(result, PERIODS[name]).assign(break_name=name))
        checks.append(leave_one_out(result).assign(break_name=name))
        effects.append(effect_of_dates(result).assign(break_name=name))
    for tables, file in ((periods, "closure_periods"), (checks, "closure_check"), (effects, "closure_effects")):
        joined = pd.concat(tables)
        joined.round(3).to_csv(OUT / f"{file}.csv", index=False)
        if file != "closure_effects":
            print(joined.round(2).to_string())
    pd.concat(days).round(2).rename_axis("day").to_csv(OUT / "closure_days.csv")
    simple = simple_check(demand, weather).round(1)
    simple.to_csv(OUT / "closure_simple_check.csv", index=False)
    print(simple.to_string())
    long = ten_years(demand, weather)
    numbers = long.select_dtypes("number").columns
    long[numbers] = long[numbers].round(1)
    long.rename_axis("financial_year").to_csv(OUT / "ten_years.csv")
    print(long.to_string())
    day_shape(demand, solar).round(0).to_csv(OUT / "ten_years_day_shape.csv", index=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
