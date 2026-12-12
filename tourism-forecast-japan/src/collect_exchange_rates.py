"""Download monthly yen rates from the European Central Bank.

Usage: python src/collect_exchange_rates.py

Output columns:
    date     first day of the month
    eur_jpy  yen for 1 euro (monthly average)
    usd_jpy, gbp_jpy, aud_jpy, cad_jpy, chf_jpy, sek_jpy, dkk_jpy, nzd_jpy
             yen for 1 unit of the other currencies (computed from the euro rates)

A higher value means a weaker yen: Japan is cheaper for visitors.
"""

import io

import pandas as pd
import requests

from config import ECB_URL, FX_CLEAN_FILE, FX_RAW_FILE, START_DATE


def download_ecb_rates() -> pd.DataFrame:
    """Return the ECB table: one row per month and currency."""
    params = {"startPeriod": START_DATE[:7], "format": "csvdata"}
    response = requests.get(ECB_URL, params=params, timeout=60)
    response.raise_for_status()
    FX_RAW_FILE.parent.mkdir(parents=True, exist_ok=True)
    FX_RAW_FILE.write_bytes(response.content)
    return pd.read_csv(io.BytesIO(response.content))


def compute_yen_rates(ecb: pd.DataFrame) -> pd.DataFrame:
    """Return one row per month with the yen rates."""
    per_euro = ecb.pivot(index="TIME_PERIOD", columns="CURRENCY", values="OBS_VALUE")
    rates = pd.DataFrame({"eur_jpy": per_euro["JPY"]})
    for currency in ("USD", "GBP", "AUD", "CAD", "CHF", "SEK", "DKK", "NZD"):
        # (yen per euro) / (dollars per euro) = yen per dollar
        rates[f"{currency.lower()}_jpy"] = per_euro["JPY"] / per_euro[currency]
    rates.index = pd.to_datetime(rates.index, format="%Y-%m").rename("date")

    expected = pd.date_range(rates.index.min(), rates.index.max(), freq="MS")
    if rates.isna().any().any() or not rates.index.equals(expected):
        raise ValueError("Missing months in the ECB rates")
    return rates.round(3).reset_index()


def collect_exchange_rates() -> pd.DataFrame:
    """Download, compute and save the monthly rates."""
    rates = compute_yen_rates(download_ecb_rates())
    FX_CLEAN_FILE.parent.mkdir(parents=True, exist_ok=True)
    rates.to_csv(FX_CLEAN_FILE, index=False)
    print(f"{len(rates)} months to {rates['date'].max():%Y-%m} -> {FX_CLEAN_FILE}")
    return rates


if __name__ == "__main__":
    collect_exchange_rates()
