"""Download the stations and the places of Tokyo from OpenStreetMap.

Usage: python src/download_osm.py

Data: © OpenStreetMap contributors, Open Database License (ODbL).
"""

import json
import time

import requests

from config import BOX, OVERPASS_URL, PLACES, RAW_FILE, STATIONS

HEADERS = {"User-Agent": "hidden-tokyo-portfolio/1.0 (python-requests)"}


def build_query(filters: list[str]) -> str:
    """Overpass query: every object in Tokyo that matches one of the filters."""
    lines = "".join(f"nwr{text}(area.tokyo)({BOX});" for text in filters)
    return f'[out:json][timeout:170];area["ISO3166-2"="JP-13"]->.tokyo;({lines});out tags center;'


def download(filters: list[str], attempts: int = 5) -> list[dict]:
    """Return the objects found. The free server is often busy: try again later."""
    for attempt in range(attempts):
        response = requests.post(OVERPASS_URL, data={"data": build_query(filters)}, headers=HEADERS, timeout=200)
        if response.ok:
            result = response.json()
            # A query stopped half-way still answers "ok", with a remark.
            if "remark" not in result and result["elements"]:
                return result["elements"]
        time.sleep(20 * (attempt + 1))
    raise RuntimeError(f"No complete answer from OpenStreetMap for {filters} (last status {response.status_code})")


def download_osm() -> None:
    """Save one list of objects for the stations and for each kind of place."""
    found = json.loads(RAW_FILE.read_text(encoding="utf-8")) if RAW_FILE.exists() else {}
    for name, filters in {"stations": STATIONS, **PLACES}.items():
        if name not in found:  # an interrupted download goes on where it stopped
            found[name] = download(filters)
            RAW_FILE.parent.mkdir(parents=True, exist_ok=True)
            RAW_FILE.write_text(json.dumps(found, ensure_ascii=False), encoding="utf-8")
            time.sleep(5)
        print(f"{name}: {len(found[name]):,}", flush=True)


if __name__ == "__main__":
    download_osm()
