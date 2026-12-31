"""How wrong is the weather forecast, and how much of the demand error comes from it?

    python src/weather_quality.py      # after src/intervals.py, src/solar.py and src/collect_observed.py

The experiment: train and test the same models again with the weather that really happened (ERA5). Nobody knows it the
day before, so this is NOT a forecast. The part of the error that disappears is roughly what the weather forecast costs.
The weather that happened is used only in this file.
"""
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

import tepco
from compare_models import LAST_DEVELOPMENT_DAY, OUT, PROJECT, WORKERS, compare, read_inputs
from features import area_weather, needs, without_ideas
from models import MODELS
from score_rules import FIRST, LAST, SEASONS
from solar import INPUTS, KEPT, sun_height
from validate import rolling_forecast
from weather import VARIABLES

RAW = PROJECT / "data" / "raw"


def observed_weather() -> pd.DataFrame:
    """ERA5, average of the eight places with the same weights and the same time stamps as the forecasts."""
    table = pd.read_csv(RAW / "observed" / "era5.csv", parse_dates=["time"])
    return pd.concat([area_weather(part, day) for day, part in table.groupby(table["time"].dt.normalize())])


def with_weather(x: pd.DataFrame, weather: pd.DataFrame) -> pd.DataFrame:
    x = x.copy()
    x[VARIABLES] = weather.reindex(x.index)[VARIABLES]
    x["heating"], x["cooling"] = needs(x["temperature_2m"])
    if x.isna().any().any():
        raise ValueError("Some observed weather is missing.")
    return x


def run(job) -> pd.Series:
    name, x, y = job
    return rolling_forecast(MODELS[name], x, y)


def temperature_errors(forecast: pd.Series, observed: pd.Series) -> pd.DataFrame:
    """Forecast minus observed, by season and for the hours of the day."""
    gap = forecast - observed
    groups = [("all", pd.Series("all days", gap.index)), ("season", pd.Series(gap.index.month.map(SEASONS), gap.index)),
              ("hour", pd.Series([f"{6 * (h // 6):02d}:00 to {6 * (h // 6) + 6:02d}:00" for h in gap.index.hour], gap.index))]
    rows = []
    for kind, group in groups:
        for name, part in gap.groupby(group, sort=False):
            rows.append({"kind": kind, "group": name, "average_error": part.abs().mean(), "bias": part.mean(),
                         "above_3_degrees_pct": (part.abs() > 3).mean() * 100})
    return pd.DataFrame(rows)


def check_stations(x_forecast_by_place: pd.DataFrame) -> pd.DataFrame:
    """Daily averages against the thermometers of JMA, for the forecast and for ERA5."""
    stations = pd.read_csv(RAW / "observed" / "jma_daily.csv", parse_dates=["day"]).set_index(["station", "day"])["temperature"]
    era5 = pd.read_csv(RAW / "observed" / "era5.csv", parse_dates=["time"])
    rows = []
    for name in stations.index.unique("station"):
        truth = stations[name]
        for source, table in (("forecast", x_forecast_by_place), ("ERA5", era5)):
            part = table[table["point"] == name]
            gap = part.groupby(part["time"].dt.normalize())["temperature_2m"].mean() - truth
            gap = gap[FIRST:LAST].dropna()
            rows.append({"station": name, "source": source, "days": len(gap), "average_error": gap.abs().mean(), "bias": gap.mean()})
    return pd.DataFrame(rows)


def main() -> int:
    import weather as archive
    x, demand = read_inputs()
    x = without_ideas(x)
    observed = observed_weather()
    scored = x.loc[FIRST:LAST]

    quality = temperature_errors(scored["temperature_2m"], observed["temperature_2m"].reindex(scored.index))
    quality.round(2).to_csv(OUT / "weather_temperature_errors.csv", index=False)
    print(quality.round(2).to_string())
    stations = check_stations(archive.load(RAW / "weather"))
    stations.round(2).to_csv(OUT / "weather_stations_check.csv", index=False)
    print(stations.round(2).to_string())

    known = with_weather(x, observed)
    solar = tepco.load(RAW / "tepco").loc[:LAST_DEVELOPMENT_DAY, "solar"].reindex(x.index)
    height = sun_height(x.index)
    solar_known = known.assign(sun_height=height)[INPUTS]
    with ProcessPoolExecutor(WORKERS) as pool:
        perfect_demand, perfect_solar = pool.map(run, [("linear_then_lightgbm", known, demand),
                                                       (KEPT, solar_known, solar)])
    real = {"demand": pd.read_pickle(RAW / "current_forecasts.pkl")["forecast"].loc[FIRST:],
            "solar": pd.read_pickle(RAW / "solar_forecasts.pkl")[KEPT].loc[FIRST:]}
    day = scored.index.normalize()
    temperature = (scored["temperature_2m"] - observed["temperature_2m"].reindex(scored.index)).groupby(day).mean()
    daily = pd.DataFrame({"temperature_forecast_minus_observed": temperature})
    rows = []
    for target, truth, perfect in (("demand", demand, perfect_demand), ("solar", solar, perfect_solar.clip(lower=0))):
        keep = np.ones(len(scored), bool) if target == "demand" else sun_height(scored.index) > 0
        errors = {"forecast weather": real[target] - truth[scored.index], "observed weather": perfect - truth[scored.index]}
        table = pd.DataFrame({name: gap[keep].abs().groupby(day[keep]).mean() for name, gap in errors.items()})
        daily[f"{target}_error"] = table["forecast weather"]
        daily[f"{target}_error_observed_weather"] = table["observed weather"]
        daily[f"{target}_bias"] = errors["forecast weather"][keep].groupby(day[keep]).mean()
        long = table.rename_axis("day").reset_index().melt("day", var_name="rule", value_name="mae_mw")
        gain = compare(long, [("observed weather", "forecast weather")]).iloc[0]
        rows.append({"target": target, "error_forecast_weather": table["forecast weather"].mean(),
                     "error_observed_weather": table["observed weather"].mean(), "due_to_weather_mw": gain["gain_mw"],
                     "low_95": gain["low_95"], "high_95": gain["high_95"],
                     "due_to_weather_pct": gain["gain_mw"] / table["forecast weather"].mean() * 100})
        for season, part in table.groupby(table.index.month.map(SEASONS), sort=False):
            print(target, season, part.mean().round(0).to_dict())
    result = pd.DataFrame(rows)
    result.round(1).to_csv(OUT / "weather_cost.csv", index=False)
    daily.round(2).rename_axis("day").to_csv(OUT / "weather_daily.csv")
    print(result.round(1).to_string())
    print("Rank correlation, demand error and size of the temperature error:",
          round(daily["demand_error"].rank().corr(daily["temperature_forecast_minus_observed"].abs().rank()), 2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
