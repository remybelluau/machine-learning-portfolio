"""Second version of the demand model (notebook 03): new limits, then three ideas, one at a time and together.

    python src/improve.py

Rule written before seeing any result: an idea is kept only if its 95% interval of the gain is above zero.
Same scored days as before. Every version is trained on the same days, from 23 March 2024: the week before is needed
to know the weather of the compared days.
"""
import sys
from concurrent.futures import ProcessPoolExecutor

import pandas as pd

from compare_models import BEST, MEASURES, OUT, WORKERS, compare, daily_errors, first_version, read_inputs
from features import IDEAS, without_ideas
from models import MODELS
from validate import rolling_forecast

FIRST_TRAINING_DAY = "2024-03-23"


def versions(x: pd.DataFrame) -> dict[str, pd.DataFrame]:
    base = without_ideas(x)
    tables = {"first version": first_version(x), "new limits": base}
    tables |= {f"+ {name}": x[[*base.columns, *columns]] for name, columns in IDEAS.items()}
    return tables | {"+ all three": x}


def forecast(job) -> pd.Series:
    x, y = job
    return rolling_forecast(MODELS[BEST], x, y)


def main() -> int:
    x, y = read_inputs()
    x, y = x.loc[FIRST_TRAINING_DAY:], y.loc[FIRST_TRAINING_DAY:]
    if x.isna().any().any():
        raise SystemExit("Some inputs are empty.")
    tables = versions(x)
    with ProcessPoolExecutor(WORKERS) as pool:
        forecasts = pd.DataFrame(dict(zip(tables, pool.map(forecast, [(table, y) for table in tables.values()]))))
    forecasts.to_pickle(OUT.parent / "raw" / "improvement_forecasts.pkl")
    errors = pd.concat([daily_errors(forecasts[name], y, name) for name in tables]).rename(columns={"rule": "version"})
    errors.to_csv(OUT / "improvement_daily_errors.csv", index=False, float_format="%.2f")
    summary = errors.groupby("version", sort=False)[MEASURES].mean()
    seasons = errors.pivot_table(index="version", columns="season", values="mae_mw", sort=False)
    summary = summary.join(seasons).round(2)
    summary.to_csv(OUT / "improvement_score.csv")
    pairs = [("new limits", "first version")] + [(name, "new limits") for name in tables if name.startswith("+")]
    pairs += [("+ all three", "first version")]
    gains = compare(errors.rename(columns={"version": "rule"}), pairs).rename(columns={"model": "version"}).round(1)
    gains.to_csv(OUT / "improvement_gain.csv", index=False)
    print(summary.to_string(), "\n\n", gains.to_string())
    return 0


if __name__ == "__main__":
    sys.exit(main())
