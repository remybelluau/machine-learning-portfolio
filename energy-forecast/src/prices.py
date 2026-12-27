"""Prices of the Tokyo area: JEPX day-ahead market, and the imbalance price that settles what was not planned.

    python src/prices.py       # download the imbalance prices, then check both

Sources: https://www.jepx.jp/ and https://www.imbalanceprices-cs.jp/
JEPX: by hand, with the download button of its day-ahead page. Save the financial years 2024 and 2025 as
data/raw/prices/spot_2024.csv and spot_2025.csv.
Imbalance prices: the site asks every visitor to accept its conditions. Read and accept them in a browser first.
The files stay in data/raw/, which is not in Git, and no original price is published. Development period only.
"""
import io
import json
import sys
import time
from pathlib import Path

import pandas as pd

from tepco import get, save

FOLDER = Path(__file__).resolve().parents[1] / "data" / "raw" / "prices"
FIRST_DAY, LAST_DAY = "2024-12-01", "2025-11-30"
IMBALANCE = "https://www.imbalanceprices-cs.jp/"


def last_versions() -> dict[str, str]:
    """Month -> address of its latest file. Prices are corrected after publication: the number at the end changes."""
    files = json.loads(get(IMBALANCE + "imbalance-price-list/priceList"))["imbalance_list"]
    return {file["path"].split("/")[2][:6]: "public/price/" + file["path"] for file in files}


def slots(table: pd.DataFrame, day: str, number: str, form: str) -> pd.DatetimeIndex:
    """Half-hour 1 starts at 0:00."""
    start = pd.to_datetime(table[day].astype(str), format=form) + (table[number].astype(int) - 1) * pd.Timedelta(minutes=30)
    return pd.DatetimeIndex(start, name="start")


def read_spot(content: bytes) -> pd.Series:
    table = pd.read_csv(io.StringIO(content.decode("cp932")))
    names = [column for column in table if column.startswith("エリアプライス東京")]
    if len(names) != 1 or "円/kWh" not in names[0]:
        raise ValueError(f"JEPX: Tokyo price not found in {list(table)[:12]}")
    return pd.Series(table[names[0]].to_numpy(float), slots(table, "受渡日", "時刻コード", "%Y/%m/%d"), name="spot")


def read_imbalance(content: bytes) -> pd.DataFrame:
    """`surplus`: paid for what is left over. `shortage`: charged for what is missing. Both in yen per kWh."""
    lines = content.decode("cp932").splitlines()
    groups, head = pd.read_csv(io.StringIO("\n".join(lines[2:4])), header=None).to_numpy()
    if "円/kWh" not in lines[0] or not lines[3].startswith('T,"日付"'):
        raise ValueError(f"Imbalance prices: unknown format {lines[0][:60]}")
    kinds = pd.Series(groups).where(pd.Series(groups).astype(str).str.contains("インバランス料金単価")).ffill()
    tokyo = {kinds[number]: number for number, name in enumerate(head) if name == "東京"}
    if set(tokyo) != {"余剰インバランス料金単価", "不足インバランス料金単価"}:
        raise ValueError(f"Imbalance prices: Tokyo columns not found {tokyo}")
    table = pd.read_csv(io.StringIO("\n".join(line for line in lines if line.startswith("D,"))), header=None)
    index = slots(table, 1, 2, "%Y%m%d")
    return pd.DataFrame({"surplus": table[tokyo["余剰インバランス料金単価"]].to_numpy(float),
                         "shortage": table[tokyo["不足インバランス料金単価"]].to_numpy(float)}, index)


def load(folder: Path = FOLDER) -> pd.DataFrame:
    spot = pd.concat([read_spot(path.read_bytes()) for path in sorted(folder.glob("spot_*.csv"))])
    imbalance = pd.concat([read_imbalance(path.read_bytes()) for path in sorted(folder.glob("imbalance_*.csv"))])
    table = pd.concat([spot.loc[FIRST_DAY:LAST_DAY], imbalance.loc[FIRST_DAY:LAST_DAY]], axis=1)
    expected = pd.date_range(FIRST_DAY, pd.Timestamp(LAST_DAY) + pd.Timedelta(hours=23.5), freq="30min")
    if not table.index.equals(expected) or table.isna().any().any():
        raise ValueError("Some half-hours are missing, duplicated or empty.")
    return table


def main() -> int:
    FOLDER.mkdir(parents=True, exist_ok=True)
    now = pd.Timestamp.now(tz="Asia/Tokyo")
    addresses = last_versions()
    for month in pd.period_range(FIRST_DAY, LAST_DAY, freq="M").strftime("%Y%m"):
        content = get(IMBALANCE + addresses[month])
        print("Imbalance", month, addresses[month][-6:-4], save(FOLDER / f"imbalance_{month}.csv", content, now))
        time.sleep(1)
    print(load().describe().round(2).to_string())
    return 0


if __name__ == "__main__":
    sys.exit(main())
