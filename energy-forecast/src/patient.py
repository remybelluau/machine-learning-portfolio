"""Download a file and try again when the connection is lost.

On 28 December 2026 the first run on GitHub failed: many connections to Open-Meteo never opened. A lost connection or
a breakdown of the server (5xx) is worth another try. A refusal such as 404 is not. "Too many calls" (429) is
handled in src/collect_weather.py, which waits longer.
"""
import time
import urllib.error

import tepco

WAITS = (5, 15, 45)  # seconds before the 2nd, 3rd and 4th try


def get(url: str, fetch=tepco.get) -> bytes:
    for wait in WAITS:
        try:
            return fetch(url)
        except urllib.error.HTTPError as error:
            if error.code < 500:
                raise
        except OSError:  # URLError, TimeoutError and ConnectionError are all OSError
            pass
        time.sleep(wait)
    return fetch(url)
