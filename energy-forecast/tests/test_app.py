"""Every page of the app opens in both languages, without a network."""
import urllib.error
from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

import tepco

APP = str(Path(__file__).resolve().parents[1] / "app" / "streamlit_app.py")


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    read_csv = pd.read_csv

    def local_only(place, *arguments, **options):
        if str(place).startswith("http"):
            raise urllib.error.URLError("no network in the tests")
        return read_csv(place, *arguments, **options)

    monkeypatch.setattr(pd, "read_csv", local_only)
    monkeypatch.setattr(tepco, "get", lambda url: (_ for _ in ()).throw(urllib.error.URLError("no network in the tests")))


def words(app):
    return " ".join(str(part.value) for kind in ("header", "subheader", "caption", "markdown", "info", "warning") for part in getattr(app, kind))


@pytest.mark.parametrize("page, english, french", [
    ("tomorrow", "Demand by half-hour", "Demande par demi-heure"),
    ("track_record", "Can this forecast be trusted?", "Peut-on faire confiance"),
    ("track_record", "were forecast after 10:00 or rebuilt", "ont été prévus après 10\u202fh ou reconstitués"),
    ("method", "How it works", "Comment ça marche")])
def test_pages_open_in_both_languages(page, english, french):
    source = Path(APP).read_text(encoding="utf-8").replace("__file__", repr(APP))
    source = source.replace("default=True)", ")").replace(f"st.Page({page},", f"st.Page({page}, default=True,")
    for code, expected in (("en", english), ("fr", french)):
        app = AppTest.from_string(source, default_timeout=60)
        app.session_state["language"] = code
        app.run()
        assert not app.exception, app.exception
        assert expected in words(app)
