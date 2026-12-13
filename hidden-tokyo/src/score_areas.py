"""Rank the areas of Tokyo: signs of everyday life, minus signs of tourism.

Usage: python src/score_areas.py   (after count_places.py)

Each count is turned into an index from 0 (nothing) to 1 (like the top 1% of the stations), on
a log scale: 20 cafes instead of 10 matters more than 120 instead of 110.

    character = average of the four themes of config.THEMES
    tourism   = strongest of the three signs of config.TOURISM (many hotels are enough)
    score     = character - penalty x tourism

The weights are a choice, not a truth. So the ranking is computed again 1,000 times
with other weights, penalties and walking distances: `stability` is the share of these
versions where the area stays in the first 30.

Output: data/processed/area_scores.csv, one row per area (close stations are grouped).
"""

import numpy as np
import pandas as pd

from config import (
    RANDOM_STATE, SAME_AREA_METRES, SCORES_FILE, STATIONS_FILE, THEMES, TOURISM, TOURISM_PENALTY, WALK_METRES,
)
from count_places import count_places, measure_distances

TOP = 30
VERSIONS = 1000
RADII = [500, WALK_METRES, 800]


def compute_index(stations: pd.DataFrame, kinds: list[str]) -> pd.DataFrame:
    """Counts on a log scale, from 0 (none) to 1 (as many as the top 1% of the stations, or more)."""
    counts = np.log1p(stations[kinds])
    return (counts / counts.quantile(0.99)).clip(upper=1)


def compute_indexes(stations: pd.DataFrame) -> pd.DataFrame:
    """One column per theme, and one for tourism."""
    table = pd.DataFrame({theme: compute_index(stations, kinds).mean(axis=1) for theme, kinds in THEMES.items()})
    return table.assign(tourism=compute_index(stations, TOURISM).max(axis=1))


def keep_best(score: np.ndarray, close: np.ndarray, limit: int | None = None) -> list[int]:
    """Stations from best to worst, skipping those close to a better one."""
    kept, free = [], np.ones(len(score), dtype=bool)
    for row in np.argsort(-score, kind="stable"):
        if free[row]:
            kept.append(row)
            free &= ~close[row]
            if len(kept) == limit:
                break
    return kept


def measure_stability(stations: pd.DataFrame) -> np.ndarray:
    """Share of the versions where a station, or one close to it, is in the first 30."""
    rng = np.random.default_rng(RANDOM_STATE)
    close = measure_distances(stations, stations) < SAME_AREA_METRES
    indexes = [compute_indexes(count_places(radius)) for radius in RADII]
    found = np.zeros(len(stations))
    for _ in range(VERSIONS):
        table = indexes[rng.integers(len(RADII))]
        weights = rng.dirichlet(np.full(len(THEMES), 4))  # around 25% each, often from 10% to 45%
        score = table[list(THEMES)].to_numpy() @ weights - rng.uniform(0.25, 1) * table["tourism"].to_numpy()
        found += close[keep_best(score, close, TOP)].any(axis=0)
    return found / VERSIONS


def score_areas() -> pd.DataFrame:
    """Compute and save the ranking."""
    stations = pd.read_csv(STATIONS_FILE)
    table = pd.concat([stations, compute_indexes(stations).add_suffix("_index")], axis=1)
    table["character"] = table[[f"{theme}_index" for theme in THEMES]].mean(axis=1)
    table["score"] = table["character"] - TOURISM_PENALTY * table["tourism_index"]
    table["stability"] = measure_stability(stations)
    close = measure_distances(stations, stations) < SAME_AREA_METRES
    table = table.iloc[keep_best(table["score"].to_numpy(), close)].reset_index(drop=True)
    table.insert(0, "rank", table.index + 1)
    table.round(3).to_csv(SCORES_FILE, index=False, encoding="utf-8")
    print(f"{len(table)} areas -> {SCORES_FILE}")
    return table


if __name__ == "__main__":
    score_areas()
