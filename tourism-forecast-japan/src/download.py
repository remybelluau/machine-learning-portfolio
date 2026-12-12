"""Download a file once and keep it in data/raw."""

from pathlib import Path

import requests

TIMEOUT_SECONDS = 120
# First bytes of the real files: this catches an HTML error page.
SIGNATURES = {".xlsx": b"PK", ".zip": b"PK", ".xls": b"\xd0\xcf\x11\xe0"}


def download_once(url: str, path: Path) -> Path:
    """Download `url` to `path`, unless the file is already there.

    Delete the file to download a new version.
    """
    if path.exists():
        return path
    response = requests.get(url, timeout=TIMEOUT_SECONDS)
    if not response.ok or not response.content.startswith(SIGNATURES[path.suffix]):
        raise RuntimeError(
            f"{url} did not return the expected file (status {response.status_code}). "
            f"Download it by hand and save it as {path}."
        )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(response.content)
    print(f"Downloaded {path.name} ({len(response.content):,} bytes)")
    return path
