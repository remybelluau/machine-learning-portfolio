"""Download and read TEPCO's supply and demand files (one per month, one row per half-hour).

Source: https://www.tepco.co.jp/forecast/html/area_jukyu-j.html
The files stay in data/raw/, which is not in Git.
"""
import hashlib
import io
import time
import urllib.request
from pathlib import Path

import pandas as pd

URL = "https://www.tepco.co.jp/forecast/html/images/eria_jukyu_{}_03.csv"
FIRST_MONTH = "2024-02"
AGENT = {"User-Agent": "energy-forecast (personal project)"}
# Japanese name in the file -> name used in this project. All values are average MW.
COLUMNS = {
    "エリア需要": "demand",
    "太陽光発電実績": "solar",
    "太陽光出力制御量": "solar_curtailed",
    "合計": "supply_total",
}


def get(url: str) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=60) as answer:
        return answer.read()


def save(path: Path, content: bytes, now: pd.Timestamp) -> str:
    """Write the file. TEPCO corrects past values without notice, so a replaced version is kept aside."""
    if path.exists():
        if path.read_bytes() == content:
            return "unchanged"
        old = path.parent / "replaced"
        old.mkdir(exist_ok=True)
        path.rename(old / f"{path.stem}_until_{now:%Y%m%d_%H%M%S}.csv")
        path.write_bytes(content)
        return "changed"
    path.write_bytes(content)
    return "new"


def download(folder: Path, last_month: str, fetch=get, pause: float = 1.0, only_last: int | None = None) -> pd.DataFrame:
    """Download every month again, or only the last ones, and say which files are new or changed. Any failure stops the script."""
    folder.mkdir(parents=True, exist_ok=True)
    now = pd.Timestamp.now(tz="Asia/Tokyo")
    log = []
    months = pd.period_range(FIRST_MONTH, last_month, freq="M")
    for month in months[-only_last:] if only_last else months:
        content = fetch(URL.format(month.strftime("%Y%m")))
        path = folder / f"eria_jukyu_{month.strftime('%Y%m')}_03.csv"
        log.append({"file": path.name, "downloaded_at": now.isoformat(timespec="seconds"),
                    "status": save(path, content, now), "bytes": len(content),
                    "sha256": hashlib.sha256(content).hexdigest()})
        time.sleep(pause)  # be polite to the server
    return pd.DataFrame(log)


def read_month(path: Path) -> pd.DataFrame:
    return read_bytes(path.read_bytes(), path.name)


def read_bytes(raw: bytes, name: str) -> pd.DataFrame:
    """Return one row per half-hour. The index is the START of the half-hour, Japan time."""
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp932")
    table = pd.read_csv(io.StringIO(text), skiprows=1)
    missing = ({"DATE", "TIME"} | set(COLUMNS)) - set(table.columns)
    if missing:
        raise ValueError(f"{name}: columns not found {sorted(missing)}. Did TEPCO change the format?")
    unit = text.splitlines()[0]
    if "MW" not in unit:
        raise ValueError(f"{name}: the unit is no longer MW: {unit[:40]}")
    table = table.dropna(subset=["DATE", "TIME"])
    start = pd.to_datetime(table["DATE"] + " " + table["TIME"], format="%Y/%m/%d %H:%M")
    values = table[list(COLUMNS)].rename(columns=COLUMNS).apply(pd.to_numeric, errors="coerce")
    values.index = pd.DatetimeIndex(start, name="start")
    return values


def load(folder: Path) -> pd.DataFrame:
    files = sorted(folder.glob("eria_jukyu_*_03.csv"))
    if not files:
        raise FileNotFoundError(f"No TEPCO file in {folder}")
    return pd.concat([read_month(path) for path in files])
