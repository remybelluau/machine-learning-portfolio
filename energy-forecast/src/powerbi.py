"""Files for Power BI: one Excel workbook, and the values that its measures must give.

    python src/powerbi.py

Excel keeps the type of each column: with CSV files, a computer set in French could read 2.5 as text.
The workbook only holds our own results (errors, forecasts, counts): no TEPCO figure and no original price.
"""
import sys

import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.table import Table, TableStyleInfo

from closures import effect
from compare_models import OUT, PROJECT
from days import is_off
from forecast_daily import DAILY
from score_rules import SEASONS

FOLDER = PROJECT / "dashboard"
WORKBOOK, CHECK = FOLDER / "energy_forecast.xlsx", FOLDER / "check_values.md"
NAMES = {"main model": "Model", "with closures": "Model with Obon and New Year", "last_similar_day": "Simple rule",
         "linear": "Linear alone", "lightgbm": "LightGBM alone", "last_week": "Same time last week"}


def kind_of_date(day: pd.Timestamp) -> str:
    if effect(day) != 1:
        return "Around Obon and New Year"
    if not is_off(day):
        return "Working day"
    return "Weekend" if day.day_of_week >= 5 else "Public holiday, Monday to Friday"


def date_table(first, last) -> pd.DataFrame:
    days = pd.date_range(first, last)
    return pd.DataFrame({"date": days, "year": days.year, "month_start": days.to_period("M").start_time, "month_number": days.month,
                         "month_name": days.strftime("%b"), "weekday_number": days.day_of_week + 1, "weekday_name": days.strftime("%a"),
                         "season": days.month.map(SEASONS).str.capitalize(), "kind_of_day": [kind_of_date(day) for day in days],
                         "period": np.select([days <= "2025-11-30", days <= "2026-11-30"], ["Development year", "Final test"], "Since the test")})


def next_day(day: pd.Timestamp) -> pd.DataFrame:
    """The 48 half-hours of the last forecast, with the limits of its published 80% interval, in GW."""
    hours = pd.read_csv(DAILY / "half_hours" / f"{day:%Y-%m}.csv", parse_dates=["start"])
    hours = hours[hours["start"].dt.normalize() == day].reset_index(drop=True)
    return pd.DataFrame({"start": hours["start"], "forecast_gw": hours["demand_forecast"] / 1000,
                         "low_80_gw": hours["demand_published_low_80"] / 1000, "high_80_gw": hours["demand_published_high_80"] / 1000})


def build_tables() -> dict[str, pd.DataFrame]:
    final = pd.read_csv(OUT / "final_daily_errors.csv", parse_dates=["day"])
    development = [pd.read_csv(OUT / name, parse_dates=["day"]) for name in ("current_model_daily_errors.csv", "rules_daily_errors.csv")]
    development = pd.concat([development[0].assign(rule="main model"), development[1]])
    errors = pd.concat([development, final])[["day", "rule", "mae_mw", "mape_pct", "peak_error_mw"]]
    errors = errors.assign(forecast=errors.pop("rule").map(NAMES), mape=errors.pop("mape_pct") / 100).rename(columns={"day": "date"})
    cost = pd.read_csv(OUT / "cost_daily.csv", parse_dates=["day"]).melt("day", var_name="forecast", value_name="cost_million_yen")
    cost["forecast"] = cost["forecast"].map({"model": "Model", "last similar day": "Simple rule"})
    intervals = pd.read_csv(OUT / "final_intervals.csv").query("kind != 'all'")
    days = pd.read_csv(DAILY / "days.csv", parse_dates=["day"])
    scores = pd.read_csv(DAILY / "scores.csv", parse_dates=["day"])
    daily = days.merge(scores.drop(columns="kind"), on="day", how="left").rename(columns={"day": "date", "kind": "made"})
    return {
        "dim_date": date_table("2024-12-01", days["day"].max()),
        "dim_forecast": pd.DataFrame({"forecast": list(NAMES.values()), "sort_order": range(1, len(NAMES) + 1)}),
        "fact_errors": errors[["date", "forecast", "mae_mw", "mape", "peak_error_mw"]],
        "fact_cost": cost.rename(columns={"day": "date"}),
        "fact_intervals": pd.DataFrame({"promise": intervals["level"] / 100, "group": intervals["group"].replace("day off, monday to friday", "Day off, Monday to Friday").str.replace(r"^[a-z]", lambda first: first[0].upper(), regex=True),
                                        "group_type": intervals["kind"].str.capitalize(), "days": intervals["days"],
                                        "inside": intervals["inside_pct"] / 100}),
        "fact_daily": daily[["date", "made", "peak_mw", "peak_hour", "energy_gwh", "very_high_probability", "temperature_min",
                             "temperature_max", "solar_gwh", "mae_mw", "rule_mae_mw", "demand_inside_80_pct"]],
        "fact_next_day": next_day(days["day"].max()),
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
            sheet.column_dimensions[letter].width = 18
            if pd.api.types.is_datetime64_any_dtype(table[column]):
                for cell in sheet[letter][1:]:
                    cell.number_format = "yyyy-mm-dd hh:mm" if column == "start" else "yyyy-mm-dd"
        shape = Table(displayName=name, ref=f"A1:{get_column_letter(table.shape[1])}{len(table) + 1}")
        shape.tableStyleInfo = TableStyleInfo(name="TableStyleLight1", showRowStripes=False)
        sheet.add_table(shape)
        sheet.freeze_panes = "A2"
    path.parent.mkdir(parents=True, exist_ok=True)
    book.save(path)


def check_values(tables: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """What the measures must give for each period, calculated here without Power BI."""
    dates = tables["dim_date"].set_index("date")["period"]
    errors = tables["fact_errors"].assign(period=lambda table: table["date"].map(dates))
    mean = errors.pivot_table(index="period", columns="forecast", values=["mae_mw", "mape"])
    pairs = errors.pivot(index="date", columns="forecast", values="mae_mw")
    better = (pairs["Model"] < pairs["Simple rule"]).groupby(pairs.index.map(dates)).mean()
    cost = tables["fact_cost"].groupby("forecast")["cost_million_yen"].sum()
    result = pd.DataFrame({"Error of the model (MW)": mean["mae_mw"]["Model"].map("{:,.0f}".format),
                           "Error of the model (%)": mean["mape"]["Model"].map("{:.1%}".format),
                           "Error of the simple rule (MW)": mean["mae_mw"]["Simple rule"].map("{:,.0f}".format),
                           "Days won": better.map("{:.1%}".format)})
    result["Cost of the model (M yen)"] = [f"{cost['Model']:.1f}", ""]
    result["Cost of the simple rule (M yen)"] = [f"{cost['Simple rule']:.1f}", ""]
    return result


def main() -> int:
    tables = build_tables()
    write_workbook(tables, WORKBOOK)
    values = check_values(tables)
    lines = ["| Period | " + " | ".join(values) + " |", "| --- |" + " ---: |" * len(values.columns)]
    lines += [f"| {period} | " + " | ".join(row) + " |" for period, row in zip(values.index, values.to_numpy())]
    CHECK.write_text("# Check values\n\nWritten by [src/powerbi.py](../src/powerbi.py), without Power BI. The measures must give the same.\n"
                     "The cost was only studied on the development year.\n\n" + "\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print({name: table.shape for name, table in tables.items()}, "\n", CHECK.read_text(encoding="utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
