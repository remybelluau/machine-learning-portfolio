"""The account sheets: figures, rules and what must not be published."""

import re

import pandas as pd
import pytest

import accounts
from config import ACCOUNTS_DIR, FORECASTS_FILE, MAKERS, PROJECT_DIR


@pytest.fixture(scope="module")
def data():
    return accounts.load_inputs()


@pytest.mark.parametrize("maker", MAKERS)
def test_pages_are_up_to_date(maker, data):
    """The page in the repository is the one that the data gives today."""
    page = (ACCOUNTS_DIR / f"{maker.lower()}.md").read_text(encoding="utf-8")
    assert page == accounts.write_sheet(maker, data)


@pytest.mark.parametrize("maker", MAKERS)
def test_totals_match_the_data(maker, data):
    volumes = data["volumes"].query("maker == @maker and indicator == 'production'")
    last_year = volumes[volumes["month"] > data["last"] - pd.DateOffset(months=12)]
    regions = accounts.regions_table(maker, data)
    assert regions["now"].sum() == last_year["units"].sum()
    forecasts = pd.read_csv(FORECASTS_FILE, parse_dates=["month"]).query("maker == @maker and indicator == 'production'")
    first_year = forecasts[forecasts["month"] <= data["last"] + pd.DateOffset(months=12)]
    assert regions["next"].sum() == first_year["central"].sum()


@pytest.mark.parametrize("maker", MAKERS)
def test_pages_are_complete_and_their_links_work(maker):
    page = (ACCOUNTS_DIR / f"{maker.lower()}.md").read_text(encoding="utf-8")
    assert not re.search(r"\bnan\b|\binf\b|None|NaT", page)
    for link in re.findall(r"\]\(([^)]+)\)", page):
        assert link.startswith("https://") or (ACCOUNTS_DIR / link).resolve().exists(), link


def test_a_change_of_method_is_not_a_talking_point(data):
    """Nissan stopped counting Renault models in India: this fall is not real."""
    facts = " ".join(fact for fact, _ in accounts.talking_points("Nissan", data))
    if "Rest of the world" in accounts.not_comparable("Nissan", data):
        assert "Rest of the world: production" not in facts
        assert any("way of counting" in text for text in accounts.warnings("Nissan", data))


def test_small_forecast_changes_are_not_a_signal(data):
    for maker in MAKERS:
        regions = accounts.regions_table(maker, data)
        facts = " ".join(fact for fact, _ in accounts.talking_points(maker, data))
        for region, row in regions.iterrows():
            if abs(row["next_change"]) <= data["forecast_error"]:
                assert f"{region}: we expect" not in facts


def test_jada_is_never_used():
    """JADA data cannot be republished."""
    code = (PROJECT_DIR / "src" / "accounts.py").read_text(encoding="utf-8")
    assert not re.search(r"POWERTRAIN_FILE|load_powertrain|SCR_FILE|LOCAL_DIR", code)
    assert not any("jada" in path.read_text(encoding="utf-8").lower() for path in ACCOUNTS_DIR.glob("*.md"))


def test_zero_is_written_without_a_sign():
    assert accounts.show_pct(-0.03) == "0.0%" and accounts.show_pct(0.03) == "0.0%"
    assert accounts.show_pct(10.0) == "+10.0%" and accounts.show_pct(float("nan")) == "-"


@pytest.mark.parametrize("maker", MAKERS)
def test_shares_are_rounded_only_once(maker, data):
    """12,074 of 129,119 cars is 9.4%, but 9.3% if it is first rounded to 9.35."""
    shares = accounts.mix_changes(maker, data)
    mix = data["mix"].query("maker == @maker").set_index(["market", "period"])
    for market in shares.index:
        for period in ("recent", "year_before"):
            cars = mix.loc[("North America" if market == "outside Japan" else market, period)]
            for kind in ("without_tank", "plug_in_hybrid"):
                assert shares.loc[market, (f"{kind}_pct", period)] == pytest.approx(100 * cars[kind] / cars["sales"], abs=1e-9)


def test_the_nissan_sheet_says_that_kei_cars_are_left_out(data):
    assert any("kei cars" in text for text in accounts.warnings("Nissan", data))
