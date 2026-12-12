"""Download files into data/raw and keep a record of where they come from."""

import hashlib
import time
from datetime import datetime
from pathlib import Path

import pandas as pd
import requests

from config import RAW_DIR, SOURCE_LOG_FILE

TIMEOUT_SECONDS = 120
PAUSE_SECONDS = 0.5  # stay polite with the websites
HEADERS = {"User-Agent": "Mozilla/5.0"}
# First bytes of the real files: this catches an HTML error page.
SIGNATURES = {".xlsx": b"PK", ".xls": b"\xd0\xcf\x11\xe0", ".pdf": b"%PDF"}


class DownloadError(RuntimeError):
    """The file could not be downloaded automatically."""


def get_page(url: str) -> str | None:
    """Return the HTML of a page, or None if the page does not exist."""
    response = requests.get(url, timeout=TIMEOUT_SECONDS, headers=HEADERS)
    if response.status_code == 404:
        return None
    if not response.ok:
        raise DownloadError(f"{url} cannot be read (status {response.status_code}).")
    response.encoding = "utf-8"
    return response.text


def download_once(url: str, name: str, source: str) -> Path:
    """Save `url` as data/raw/<name>, unless the file is already there.

    Files are never overwritten: each release keeps its own name, so revised
    figures can be compared with the first ones.
    """
    path = RAW_DIR / name
    if path.exists():
        return path
    response = requests.get(url, timeout=TIMEOUT_SECONDS, headers=HEADERS)
    if not response.ok or not response.content.startswith(SIGNATURES[path.suffix]):
        raise DownloadError(
            f"{url} did not return the expected file (status {response.status_code}).\n"
            f"Download it by hand and save it as {path}."
        )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(response.content)
    _log(path, source, url)
    print(f"  downloaded {name} ({len(response.content):,} bytes)")
    time.sleep(PAUSE_SECONDS)
    return path


def source_name(path: Path) -> str:
    """Name of a raw file in the clean data and in the source log."""
    return path.relative_to(RAW_DIR).as_posix()


def _log(path: Path, source: str, url: str) -> None:
    """Add a file to the source log, replacing its previous entry."""
    log = pd.DataFrame(
        [
            {
                "source_file": source_name(path),
                "source": source,
                "url": url,
                "downloaded_at": datetime.now().astimezone().isoformat(timespec="seconds"),
                "size_bytes": path.stat().st_size,
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            }
        ]
    )
    if SOURCE_LOG_FILE.exists():
        old = pd.read_csv(SOURCE_LOG_FILE)
        log = pd.concat([old[old["source_file"] != source_name(path)], log])
    SOURCE_LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    log.sort_values("source_file").to_csv(SOURCE_LOG_FILE, index=False)
