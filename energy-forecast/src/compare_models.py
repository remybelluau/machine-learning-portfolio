"""First version of the models (notebook 02): compare them with the simple rules, then change the inputs to see what each one brings.

    python src/compare_models.py            # everything, several minutes
    python src/compare_models.py models     # only one part: models, blocks, inputs or limits

Same days as `score_rules.py`: December 2024 to November 2025. The final test year is dropped at once.
Writes errors only in data/processed/. The forecasts stay in data/raw/, which is not published.
"""
import hashlib
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

import tepco
import weather
from days import is_off
from features import build_many, without_ideas
from models import GROUPS, MODELS
from score_rules import SEASONS, day_errors
from validate import rolling_forecast

PROJECT = Path(__file__).resolve().parents[1]
OUT = PROJECT / "data" / "processed"
LAST_DEVELOPMENT_DAY = "2025-11-30"
WORKERS = 2
BEST = "linear_then_lightgbm"
MEASURES = ["mae_mw", "mape_pct", "peak_error_mw", "peak_time_error_h"]


def fingerprint() -> str:
    """Changes as soon as a raw file, or the code that builds the inputs, changes."""
    seen = hashlib.sha256()
    for name in ("days", "features", "known", "tepco", "weather"):
        seen.update((PROJECT / "src" / f"{name}.py").read_bytes())
    for path in sorted([*(PROJECT / "data/raw/tepco").glob("*.csv"), *(PROJECT / "data/raw/weather").glob("*.csv")]):
        seen.update(f"{path.name} {path.stat().st_size} {path.stat().st_mtime_ns}".encode())
    return seen.hexdigest()


def read_inputs() -> tuple[pd.DataFrame, pd.Series]:
    """Every input and the demand, for the development period. Kept on disk until the code or the data changes."""
    kept, now = PROJECT / "data" / "raw" / "inputs.pkl", fingerprint()
    if kept.exists():
        before, x, y = pd.read_pickle(kept)
        if before == now:
            return x, y
    table = tepco.load(PROJECT / "data" / "raw" / "tepco").loc[:LAST_DEVELOPMENT_DAY]
    forecasts = weather.load(PROJECT / "data" / "raw" / "weather")
    x = build_many(pd.date_range(weather.FIRST_DAY, LAST_DEVELOPMENT_DAY), table, forecasts)
    y = table["demand"].reindex(x.index)
    if without_ideas(x).isna().any().any() or y.isna().any():
        raise SystemExit("Some inputs are empty.")
    pd.to_pickle((now, x, y), kept)
    return x, y


def daily_errors(forecast: pd.Series, y: pd.Series, name: str) -> pd.DataFrame:
    rows = []
    for day, values in forecast.groupby(forecast.index.normalize()):
        rows.append({"day": day, "season": SEASONS[day.month], "kind": "off" if is_off(day) else "working",
                     "rule": name, **day_errors(y[values.index].to_numpy(), values.to_numpy())})
    return pd.DataFrame(rows)


def interval(difference: np.ndarray, draws: int = 5000) -> tuple[float, float]:
    """95% interval of an average difference. Whole weeks are redrawn: neighbouring days resemble each other."""
    n = len(difference)
    weeks = np.lib.stride_tricks.sliding_window_view(difference, 7)
    chosen = np.random.default_rng(0).integers(len(weeks), size=(draws, -(-n // 7)))
    means = weeks[chosen].reshape(draws, -1)[:, :n].mean(axis=1)
    return tuple(np.percentile(means, [2.5, 97.5]))


def compare(errors: pd.DataFrame, pairs) -> pd.DataFrame:
    """How many MW the first of each pair is better than the second, on the same days."""
    table = errors.pivot(index="day", columns="rule", values="mae_mw")
    if table.isna().any().any():
        raise SystemExit("The models were not scored on the same days.")
    rows = []
    for better, than in pairs:
        gain = (table[than] - table[better]).to_numpy()
        low, high = interval(gain)
        rows.append({"model": better, "against": than, "gain_mw": gain.mean(), "low_95": low, "high_95": high,
                     "days_better_pct": (gain > 0).mean() * 100})
    return pd.DataFrame(rows)


def score_models(x, y) -> None:
    rules = pd.read_csv(OUT / "rules_daily_errors.csv", parse_dates=["day"])
    forecasts = pd.DataFrame({name: rolling_forecast(model, x, y) for name, model in MODELS.items()})
    forecasts.to_pickle(PROJECT / "data" / "raw" / "validation_forecasts.pkl")
    errors = pd.concat([rules] + [daily_errors(forecasts[name], y, name) for name in MODELS])
    errors.to_csv(OUT / "models_daily_errors.csv", index=False, float_format="%.2f")
    groups = pd.concat([errors.assign(group=errors[column] if column else "all days") for column in (None, "season", "kind")])
    groups = groups.groupby(["group", "rule"], sort=False)
    summary = groups[MEASURES].mean()
    summary.insert(0, "days", groups.size())
    summary.round(2).to_csv(OUT / "models_score.csv")
    pairs = [(name, "last_similar_day") for name in MODELS]
    pairs += [("linear_then_lightgbm", "linear"), ("linear_then_lightgbm", "lightgbm"), ("lightgbm", "linear")]
    gains = compare(errors, pairs)
    gains.round(1).to_csv(OUT / "models_gain.csv", index=False)
    print(summary.round(2).to_string(), "\n\n", gains.round(1).to_string(), flush=True)


def one_run(job) -> pd.DataFrame:
    """Rolling validation of one model with one table of inputs. Runs in its own process."""
    name, x, y = job
    return daily_errors(rolling_forecast(MODELS[name], x, y), y, "changed")


def try_changes(x, y, changes, names, file: str) -> None:
    """Train again with other inputs. `cost_mw`: how much the error grows. `changes`: {label: function of x}."""
    labels = [(name, label) for name in names for label in changes]
    rows = []
    with ProcessPoolExecutor(WORKERS) as pool:
        full = dict(zip(names, pool.map(one_run, [(name, x, y) for name in names])))
        results = pool.map(one_run, ((name, changes[label](x), y) for name, label in labels), buffersize=WORKERS)
        for (name, label), errors in zip(labels, results):
            row = compare(pd.concat([full[name].assign(rule="full"), errors]), [("full", "changed")]).iloc[0]
            rows.append({"model": name, "change": label, "mae_mw": errors["mae_mw"].mean(), "cost_mw": row["gain_mw"],
                         "low_95": row["low_95"], "high_95": row["high_95"]})
            print({key: round(value, 1) if isinstance(value, float) else value for key, value in rows[-1].items()}, flush=True)
    pd.DataFrame(rows).round(1).to_csv(OUT / file, index=False)


def without(columns):
    return lambda x: x.drop(columns=columns)


def with_limits(heating_below: float, cooling_above: float):
    return lambda x: x.assign(heating=(heating_below - x["temperature_2m"]).clip(lower=0),
                              cooling=(x["temperature_2m"] - cooling_above).clip(lower=0))


def first_version(x: pd.DataFrame) -> pd.DataFrame:
    """The inputs of notebook 02: heating below 18 degrees C, cooling above 22, none of the later ideas."""
    return with_limits(18, 22)(without_ideas(x))


def main(parts) -> int:
    x, y = read_inputs()
    x = first_version(x)
    if "models" in parts:
        score_models(x, y)
    if "blocks" in parts:
        try_changes(x, y, {f"without {name}": without(columns) for name, columns in GROUPS.items()}, list(MODELS),
                    "ablation_blocks.csv")
    if "inputs" in parts:
        try_changes(x, y, {f"without {column}": without(column) for column in x.columns.drop("slot")}, [BEST],
                    "ablation_inputs.csv")
    if "limits" in parts:
        try_changes(x, y, {f"heating below {low}, cooling above {high}": with_limits(low, high)
                           for low in (16, 18, 20) for high in (20, 22, 24) if (low, high) != (18, 22)}, [BEST],
                    "temperature_limits.csv")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:] or ["models", "blocks", "inputs", "limits"]))
