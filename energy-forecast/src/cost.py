"""What does a forecast error cost a retailer?

    python src/cost.py       # after src/prices.py and src/intervals.py

The retailer buys its forecast on the day-ahead market. What it misses is charged at the shortage price, what is left over
is paid back at the surplus price. Against a perfect forecast, each half-hour costs:

    missing electricity:   quantity x (shortage price - day-ahead price)
    left-over electricity: quantity x (day-ahead price - surplus price)

The result can be negative: an error in the right direction earns money. A retailer cannot count on it, and must plan
what it really expects.

Assumptions: a retailer with 1% of the demand of the area, whose errors are 1% of the errors of the area. A real retailer has
its own customers, and probably larger errors in proportion. It buys everything on the day-ahead market and corrects
nothing afterwards. Taxes, fees and the effect of its own purchases on the prices are left out.

Rule written before seeing any result: the model "saves money" only if the 95% interval of the saving is above zero.
Second measure, outside this rule: the amount at stake, where gains do not cancel losses (each half-hour counts as positive).
"""
import sys

import numpy as np
import pandas as pd

import prices
import tepco
from compare_models import OUT, PROJECT, interval
from known import known_at_nine
from rules import last_similar_day
from score_rules import FIRST, LAST, NO_WEATHER

SHARE = 0.01
RULE, MODEL = "last similar day", "model"


def cost(demand: pd.Series, forecast: pd.Series, price: pd.DataFrame) -> pd.Series:
    """Yen for each half-hour. `demand` and `forecast` in average MW, prices in yen per kWh."""
    missing = (demand - forecast) * 1000 / 2  # kWh in half an hour
    settled = np.where(missing > 0, price["shortage"], price["surplus"])
    return missing * (settled - price["spot"])


def rule_forecast(table: pd.DataFrame) -> pd.Series:
    days = pd.date_range(FIRST, LAST)
    values = np.concatenate([last_similar_day(known_at_nine(day, table, NO_WEATHER)) for day in days])
    return pd.Series(values, pd.date_range(FIRST, periods=len(values), freq="30min"))


def main() -> int:
    price = prices.load()
    table = tepco.load(PROJECT / "data" / "raw" / "tepco").loc[:LAST]
    demand = table["demand"].reindex(price.index)
    forecasts = {MODEL: pd.read_pickle(PROJECT / "data" / "raw" / "current_forecasts.pkl")["forecast"].reindex(price.index),
                 RULE: rule_forecast(table).reindex(price.index)}
    if demand.isna().any() or any(forecast.isna().any() for forecast in forecasts.values()):
        raise SystemExit("Some half-hours are empty.")
    day = price.index.normalize()
    costs = {name: cost(demand, forecast, price) * SHARE for name, forecast in forecasts.items()}
    daily = pd.DataFrame({name: values.groupby(day).sum() for name, values in costs.items()})
    sold = demand.sum() / 2 * SHARE  # MWh
    rows = []
    for name, forecast in forecasts.items():
        low, high = interval(daily[name].to_numpy())
        missing, one = demand - forecast, costs[name]
        rows.append({"forecast": name, "average_error_mw": missing.abs().mean(), "cost_million_yen": daily[name].sum() / 1e6,
                     "low_95": low * len(daily) / 1e6, "high_95": high * len(daily) / 1e6,
                     "yen_per_mwh_sold": daily[name].sum() / sold, "cost_when_missing": one[missing > 0].sum() / 1e6,
                     "cost_when_left_over": one[missing < 0].sum() / 1e6, "days_with_a_gain_pct": (daily[name] < 0).mean() * 100,
                     "at_stake_million_yen": one.abs().sum() / 1e6, "usual_daily_swing_million_yen": daily[name].std() / 1e6,
                     "worst_day_million_yen": daily[name].max() / 1e6,
                     "ten_worst_days_million_yen": daily[name].nlargest(10).sum() / 1e6})
    result = pd.DataFrame(rows).round(2)
    result.to_csv(OUT / "cost_score.csv", index=False)
    stake = pd.DataFrame({name: values.abs().groupby(day).sum() for name, values in costs.items()})
    september = daily.index.month == 9
    savings = {"cost": daily[RULE] - daily[MODEL], "cost, without September": (daily[RULE] - daily[MODEL])[~september],
               "amount at stake": stake[RULE] - stake[MODEL]}
    rows = []
    for name, saving in savings.items():
        low, high = interval(saving.to_numpy())
        rows.append({"measure": name, "saving_million_yen": saving.sum() / 1e6, "low_95": low * len(saving) / 1e6,
                     "high_95": high * len(saving) / 1e6, "days_better_pct": (saving > 0).mean() * 100})
    saved = pd.DataFrame(rows).round(2)
    saved.to_csv(OUT / "cost_saving.csv", index=False)
    (daily / 1e6).round(3).rename_axis("day").to_csv(OUT / "cost_daily.csv")
    monthly = (daily.groupby(daily.index.to_period("M")).sum() / 1e6).round(2)
    monthly.rename_axis("month").to_csv(OUT / "cost_monthly.csv")
    same = (price["shortage"] == price["surplus"]).mean() * 100
    print(f"Same price for a shortage and a surplus: {same:.1f}% of the half-hours. Sold by the retailer: {sold:,.0f} MWh")
    print(result.T.to_string(), "\n\n", saved.to_string(), "\n\n", monthly.to_string())
    return 0


if __name__ == "__main__":
    sys.exit(main())
