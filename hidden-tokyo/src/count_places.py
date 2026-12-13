"""Count the places within walking distance of each station of Tokyo.

Usage: python src/count_places.py   (after download_osm.py)

Output (data/processed/stations.csv), one row per station:
    station, station_ja, lat, lon
    one column per kind of place of config.PLACES (without the chains for the kinds of config.WITHOUT_CHAINS)
    chain_cafes     cafes that belong to a chain
"""

import json
from collections import Counter

import numpy as np
import pandas as pd

from config import CHAIN_SHOPS, PLACES, RAW_FILE, SAME_STATION_METRES, STATIONS_FILE, WALK_METRES, WITHOUT_CHAINS

EARTH_RADIUS = 6_371_000  # metres


def read_places(elements: list[dict]) -> pd.DataFrame:
    """Position and names. Buildings and parks are placed at their centre."""
    rows = []
    for element in elements:
        point, tags = element.get("center", element), element["tags"]
        rows.append(
            {
                "lat": point["lat"], "lon": point["lon"], "name": tags.get("name"),
                "name_en": tags.get("name:en"), "brand": tags.get("brand"),
            }
        )
    return pd.DataFrame(rows)


def measure_distances(a: pd.DataFrame, b: pd.DataFrame) -> np.ndarray:
    """Distance in metres between every row of a and every row of b, as the crow flies."""
    lat_a, lon_a = np.radians(a["lat"].to_numpy())[:, None], np.radians(a["lon"].to_numpy())[:, None]
    lat_b, lon_b = np.radians(b["lat"].to_numpy()), np.radians(b["lon"].to_numpy())
    # Tokyo is small: the curve of the Earth between two points can be ignored.
    x, y = (lon_b - lon_a) * np.cos((lat_a + lat_b) / 2), lat_b - lat_a
    return EARTH_RADIUS * np.hypot(x, y)


def merge_stations(stations: pd.DataFrame) -> pd.DataFrame:
    """One row per station: each railway company draws its own point on the map."""
    merged = []
    for name, points in stations.groupby("name", sort=True):
        points = points.reset_index(drop=True)
        while len(points):
            near = measure_distances(points.iloc[[0]], points)[0] < SAME_STATION_METRES
            group = points[near]
            english = group["name_en"].dropna()
            merged.append(
                {
                    "station": english.mode().iloc[0] if len(english) else name, "station_ja": name,
                    "lat": group["lat"].mean(), "lon": group["lon"].mean(),
                }
            )
            points = points[~near].reset_index(drop=True)
    return pd.DataFrame(merged)


def find_chains(places: pd.DataFrame) -> pd.Series:
    """True for a place with a brand, or with a name found many times in Tokyo."""
    count = places["name"].map(Counter(places["name"].dropna()))
    return places["brand"].notna() | (count >= CHAIN_SHOPS)


def name_streets(places: pd.DataFrame) -> pd.Series:
    """Name of the shopping street: the map cuts a street in pieces, with signs and offices around."""
    return places["name"].str.extract(r"^(.*?(?:商店街|商店会|商栄会))")[0].str.replace(r"\s", "", regex=True)


def count_places(radius: int = WALK_METRES) -> pd.DataFrame:
    """Count every kind of place around each station."""
    found = json.loads(RAW_FILE.read_text(encoding="utf-8"))
    stations = merge_stations(read_places(found["stations"]))
    for kind in PLACES:
        places = read_places(found[kind])
        near = measure_distances(stations, places) <= radius
        if kind == "shopping_streets":
            streets = name_streets(places)
            stations[kind] = [streets[row].nunique() for row in near]
            continue
        if kind in WITHOUT_CHAINS:
            chain = find_chains(places).to_numpy()
            if kind == "cafes":
                stations["chain_cafes"] = near[:, chain].sum(axis=1)
            near = near[:, ~chain]
        stations[kind] = near.sum(axis=1)
    if stations.duplicated(["station_ja", "lat", "lon"]).any() or stations.isna().any().any():
        raise ValueError("Duplicated station or missing value")
    return stations


def save_stations() -> None:
    """Save the table used by score_areas.py."""
    stations = count_places()
    STATIONS_FILE.parent.mkdir(parents=True, exist_ok=True)
    stations[["lat", "lon"]] = stations[["lat", "lon"]].round(5)
    stations.to_csv(STATIONS_FILE, index=False, encoding="utf-8")
    print(f"{len(stations)} stations -> {STATIONS_FILE}")


if __name__ == "__main__":
    save_stations()
