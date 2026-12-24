"""Choose a model, forecast the next 24 months and look for unusual months.

    python src/forecast.py              forecast with the last test of the models
    python src/forecast.py --backtest   test the models again first (about 5 minutes)

Months 1 to 12 come from the model, with an interval. Months 13 to 24 are
scenarios: they follow written assumptions, not a tested model.
"""

import argparse

import numpy as np
import pandas as pd

import analysis
import backtest
from build import save
from config import ANOMALIES_FILE, BACKTEST_FILE, FORECASTS_FILE, SCORES_FILE
from models import MODELS, SEASON

COVERAGE = 0.80  # the real figure should fall in the interval 8 times out of 10
# ASSUMPTION: in the central scenario, the second year repeats the first one. No
# test supports a growth rate so far ahead.
# ASSUMPTION: the error grows like the square root of time.
SECOND_YEAR_ERROR = 2 ** 0.5
ANOMALY_LIMIT = 3.5  # usual limit for a robust score (Iglewicz and Hoaglin, 1993)


def choose_model(result: pd.DataFrame) -> str:
    """Lowest average MAPE on the selection block only."""
    return backtest.scores(result, ["block", "model"]).loc["selection", "mape"].idxmin()


def month_errors(result: pd.DataFrame, model: str) -> pd.Series:
    """Usual distance between forecast and reality for one month, by series (log)."""
    table = result[result["model"] == model]
    return np.log(table["forecast"] / table["actual"]).abs().groupby(table["series"]).quantile(COVERAGE)


def year_errors(result: pd.DataFrame, model: str) -> pd.Series:
    """Same thing for the total of 12 months (share of the total)."""
    year = result[result["model"] == model].groupby(["series", "origin"])[["forecast", "actual"]].sum()
    return (year["forecast"] / year["actual"] - 1).abs().groupby("series").quantile(COVERAGE)


def interval_coverage(result: pd.DataFrame, model: str) -> pd.Series:
    """Share of the test months inside an interval made with the selection block."""
    selection, test = (result[result["block"] == block] for block in ("selection", "test"))
    test = test[test["model"] == model]
    distance = np.log(test["forecast"] / test["actual"]).abs()
    return (distance <= test["series"].map(month_errors(selection, model))).groupby(test["series"]).mean()


def build_forecasts(series: pd.DataFrame, shocks: pd.DataFrame, result: pd.DataFrame, model: str) -> pd.DataFrame:
    """Central forecast, interval and low and high scenarios for 24 months."""
    first = backtest.forecast_model(model)(series, SEASON, shocks)
    second = first.set_index(first.index + pd.DateOffset(years=1))
    month_error, year_error = month_errors(result, model), year_errors(result, model)

    tables = []
    for year, values in ((1, first), (2, second)):
        table = values.rename_axis("month").melt(ignore_index=False, var_name="series", value_name="central")
        table = table.reset_index()
        error = table["series"].map(year_error) * (SECOND_YEAR_ERROR if year == 2 else 1)
        table["low_scenario"] = table["central"] * (1 - error).clip(lower=0)
        table["high_scenario"] = table["central"] * (1 + error)
        if year == 1:  # no interval the second year: it cannot be checked
            spread = np.exp(table["series"].map(month_error))
            table["interval_low"] = table["central"] / spread
            table["interval_high"] = table["central"] * spread
        table.insert(0, "method", model if year == 1 else "Scenario (assumptions)")
        tables.append(table)
    forecasts = pd.concat(tables, ignore_index=True)
    forecasts[["maker", "indicator", "region"]] = forecasts["series"].str.split(" | ", regex=False, expand=True)
    numbers = ["central", "interval_low", "interval_high", "low_scenario", "high_scenario"]
    forecasts[numbers] = forecasts[numbers].round().astype("Int64")
    forecasts.insert(0, "last_known_month", series.index[-1])
    return forecasts[["last_known_month", "maker", "indicator", "region", "month", "method"] + numbers]


def expected_level(series: pd.Series) -> pd.Series:
    """What each month should be: level of the last 6 months x usual season.

    Medians are used everywhere, so that one bad month does not change what is
    expected of the others.
    """
    centre = series.rolling(SEASON, center=True).mean()
    season = (series / centre).groupby(series.index.month).median()
    season = pd.Series(season.reindex(series.index.month).to_numpy(), index=series.index)
    return (series / season).shift(1).rolling(6).median() * season


def find_anomalies(series: pd.DataFrame, breaks: pd.DataFrame) -> pd.DataFrame:
    """Months far from their expected level, compared with the usual gaps of the series."""
    tables = []
    for name, units in series.items():
        maker, indicator, region = name.split(" | ")
        expected = expected_level(units)
        gap = np.log(units.clip(lower=1) / expected)
        score = 0.6745 * (gap - gap.median()) / (gap - gap.median()).abs().median()
        found = score.index[score.abs() > ANOMALY_LIMIT]
        known = breaks[breaks["maker"].isin([maker, "All"]) & breaks["indicator"].isin([indicator, "all"])
                       & breaks["region"].isin([region, "all"])]
        events = [known[(known["start"] <= month) & (known["end"] >= month)] for month in found]
        tables.append(pd.DataFrame({
            "maker": maker, "indicator": indicator, "region": region, "month": found,
            "units": units[found].astype(int).to_numpy(),
            "expected": expected[found].round().astype(int).to_numpy(),
            "score": score[found].round(1).to_numpy(),
            "one_off": [bool((event["type"] == "one-off").any()) for event in events],
            "known_event": ["; ".join(event["cause"]) for event in events],
        }))
    anomalies = pd.concat(tables, ignore_index=True)
    anomalies.insert(6, "gap_pct", (100 * (anomalies["units"] / anomalies["expected"] - 1)).round(1))
    return anomalies.sort_values(["month", "maker", "region"], ignore_index=True)


def remove_one_off(series: pd.DataFrame, anomalies: pd.DataFrame) -> pd.DataFrame:
    """Replace the months of a one-off event by their expected level.

    ASSUMPTION: an earthquake does not come back the same month of the next
    year, but a model that looks at the same month of last year believes it.
    Only for events with a source (type "one-off" in series_breaks.csv) that the
    detection confirms. The published figures are not changed.
    """
    cleaned = series.copy()
    for row in anomalies[anomalies["one_off"]].itertuples():
        cleaned.loc[row.month, f"{row.maker} | {row.indicator} | {row.region}"] = row.expected
    return cleaned


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--backtest", action="store_true", help="test the models again")
    options = parser.parse_args()

    series = analysis.forecast_series(analysis.load_volumes())
    breaks = analysis.load_breaks()
    shocks = analysis.market_shocks(breaks)

    if options.backtest or not BACKTEST_FILE.exists():
        print(f"Testing {len(MODELS)} models on {len(series.columns)} series, about 5 minutes...")
        save(backtest.add_average(backtest.run(series, shocks)).round({"forecast": 1}), BACKTEST_FILE)
    result = pd.read_csv(BACKTEST_FILE, parse_dates=["month", "origin"])

    scores = backtest.scores(result, ["block", "model"]).round(2).reset_index()
    model = choose_model(result)
    scores["chosen"] = scores["model"] == model
    save(scores, SCORES_FILE)
    anomalies = find_anomalies(series, breaks)
    history = remove_one_off(series, anomalies)
    save(build_forecasts(history, shocks, result, model), FORECASTS_FILE)
    save(anomalies, ANOMALIES_FILE)

    print(scores.to_string(index=False))
    print(f"\nChosen model: {model}. Months inside the interval in the test: "
          f"{interval_coverage(result, model).mean():.0%} (target {COVERAGE:.0%})")
    print(f"Forecasts after {series.index[-1]:%B %Y}: {FORECASTS_FILE.name}. Unusual months: {len(anomalies)}")


if __name__ == "__main__":
    main()
