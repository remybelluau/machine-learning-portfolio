"""Download the official JNTO file of monthly visitor arrivals by country.

Usage: python src/download_jnto.py
"""

import re
from urllib.parse import urljoin

import requests

from config import JNTO_PAGE_URL, JNTO_RAW_FILE

TIMEOUT_SECONDS = 60


def find_excel_url(page_url: str = JNTO_PAGE_URL) -> str:
    """Return the link of the Excel file shown on the JNTO page.

    The file name changes with every release, so it cannot be hard-coded.
    """
    response = requests.get(page_url, timeout=TIMEOUT_SECONDS)
    response.raise_for_status()
    links = set(re.findall(r'href="([^"]+\.xlsx)"', response.text))
    if len(links) != 1:
        raise RuntimeError(
            f"Expected 1 Excel link on {page_url}, found {len(links)}: {sorted(links)}. "
            f"Download the 2003-to-date file by hand and save it as {JNTO_RAW_FILE}."
        )
    return urljoin(page_url, links.pop())


def download_jnto() -> None:
    """Save the latest JNTO file in data/raw."""
    url = find_excel_url()
    response = requests.get(url, timeout=TIMEOUT_SECONDS)
    response.raise_for_status()
    # An .xlsx file is a zip archive: this catches an HTML error page.
    if not response.content.startswith(b"PK"):
        raise RuntimeError(f"{url} did not return an Excel file.")
    JNTO_RAW_FILE.parent.mkdir(parents=True, exist_ok=True)
    JNTO_RAW_FILE.write_bytes(response.content)
    print(f"Downloaded {url}\n  -> {JNTO_RAW_FILE} ({len(response.content):,} bytes)")


if __name__ == "__main__":
    download_jnto()
