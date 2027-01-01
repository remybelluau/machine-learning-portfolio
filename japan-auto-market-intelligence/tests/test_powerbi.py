"""Files for Power BI: types, keys, formulas and what must not be published."""

import json
import re
import subprocess

import pandas as pd
import pytest

import powerbi
from config import DASHBOARD_DIR, POWERBI_CHECK_FILE, POWERBI_FILE, POWERBI_JADA_FILE, PROJECT_DIR, RAW_DIR

KEYS = {"month": "dim_date", "maker": "dim_maker", "region": "dim_region", "product": "dim_product",
        "scenario": "dim_scenario"}
DAX = (DASHBOARD_DIR / "measures.dax").read_text(encoding="utf-8")
CODE = re.sub(r"//.*", "", DAX)


@pytest.fixture(scope="module")
def tables():
    return pd.read_excel(POWERBI_FILE, sheet_name=None, engine="openpyxl")


@pytest.mark.skipif(not any((RAW_DIR / "toyota").glob("toyota_*.xlsx")),
                    reason="The carmakers' files are not in Git: run python src/update.py")
def test_workbook_is_up_to_date(tables):
    current = powerbi.build_tables()
    assert list(tables) == list(current)
    for name, table in current.items():
        pd.testing.assert_frame_equal(tables[name], table.reset_index(drop=True), check_dtype=False, obj=name)


def test_every_key_exists_in_its_dimension(tables):
    """A missing key would create an empty line in the filters of Power BI."""
    for name, table in tables.items():
        for column in set(table.columns) & set(KEYS):
            dimension = tables[KEYS[column]]
            assert dimension[column].is_unique
            assert table[column].isin(dimension[column]).all(), (name, column)


def test_dates_are_dates(tables):
    for name in ("dim_date", "fact_volumes", "fact_forecasts", "fact_cpower"):
        assert pd.api.types.is_datetime64_any_dtype(tables[name]["month"])


def test_formulas_only_use_existing_columns_and_measures(tables):
    measures = re.findall(r"MEASURE key_measures\[([^\]]+)\]", CODE)
    assert len(measures) == len(set(measures)) > 20
    for table, column in re.findall(r"(\w+)\[([^\]]+)\]", CODE):
        assert table == "key_measures" or column in tables[table].columns, f"{table}[{column}]"
    used = set(re.findall(r"(?<!\w)\[([^\]]+)\]", CODE))
    assert used <= set(measures), used - set(measures)
    assert CODE.count("(") == CODE.count(")")


def test_filter_values_exist_in_the_data(tables):
    """A formula that filters on a misspelled word would silently return nothing."""
    found = re.findall(r'(\w+)\[(\w+)\] = "([^"]+)"', CODE)
    assert len(found) >= 10
    for table, column, value in found:
        assert value in set(tables[table][column]), (table, column, value)


def test_check_page_matches_the_account_sheets(tables):
    page = POWERBI_CHECK_FILE.read_text(encoding="utf-8")
    for maker in ("toyota", "honda", "nissan"):
        sheet = (PROJECT_DIR / "accounts" / f"{maker}.md").read_text(encoding="utf-8")
        production = re.search(r"Production, worldwide[^|]*\| ([\d,]+)", sheet).group(1)
        tanks = re.search(r"\| Fuel tank \| [\d,]+ \| ([\d,]+)", sheet).group(1)
        assert production in page and tanks in page


def test_theme_is_valid():
    theme = json.loads((DASHBOARD_DIR / "theme.json").read_text(encoding="utf-8"))
    assert theme["name"] and all(re.fullmatch(r"#[0-9a-fA-F]{6}", color) for color in theme["dataColors"])


def test_jada_stays_local(tables):
    assert "jada" not in " ".join(tables).lower()
    assert "registrations" not in set(tables["fact_volumes"]["indicator"])
    path = str(POWERBI_JADA_FILE.relative_to(PROJECT_DIR))
    assert subprocess.run(["git", "check-ignore", "-q", path], cwd=PROJECT_DIR, check=False).returncode == 0


def test_causes_explain_the_change_of_the_demand(tables):
    """Last 12 months + effect of production + effect of electric cars = next 12 months."""
    now = tables["fact_tanks_last_12m"].groupby("product")["units"].sum()
    effects = tables["fact_drivers"].groupby("product")[["production_effect", "electrification_effect"]].sum().sum(axis=1)
    demand = tables["fact_cpower"].query("horizon == 'Year 1' and volume_scenario == 'central' "
                                         "and electrification_scenario == 'central'").groupby("product")["units"].sum()
    for product in ("Fuel tank", "Pressurised fuel tank"):
        assert abs(now[product] + effects[product] - demand[product]) < 50, product  # rounding only


def test_sliders_can_be_neutral(tables):
    """Zero must be on both sliders: it gives back the central forecast."""
    production, electric = tables["what_if_production"]["production_change"], tables["what_if_electric"]["extra_points"]
    assert 0 in set(production) and (production.min(), production.max()) == (-40, 20)
    assert 0 in set(electric) and (electric.min(), electric.max()) == (0, 30)


def test_report_has_its_pages_and_measures():
    report = DASHBOARD_DIR / "report"
    pages = [json.loads(file.read_text(encoding="utf-8"))["displayName"]
             for file in (report / "auto_market.Report" / "definition" / "pages").glob("*/page.json")]
    assert sorted(pages) == sorted(["Market", "Powertrains", "Forecasts", "C-Power", "Why and what if",
                                   "H2-Power", "Accounts"])
    model = (report / "auto_market.SemanticModel" / "definition" / "tables" / "key_measures.tmdl").read_text(encoding="utf-8")
    in_report = {name.strip("'") for name in re.findall(r"^\tmeasure ('[^']+'|\S+)", model, flags=re.MULTILINE)}
    assert in_report == set(re.findall(r"MEASURE key_measures\[([^\]]+)\]", CODE))


def test_report_holds_no_private_data():
    tracked = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard", "dashboard/report"],
                             cwd=PROJECT_DIR, capture_output=True, text=True, check=True).stdout.splitlines()
    assert tracked
    for name in tracked:
        assert ".pbi/" not in name and not name.endswith((".abf", ".pbix")), name
        assert not re.search(r"jada|c:\\+users|@gmail", (PROJECT_DIR / name).read_text(encoding="utf-8"), re.IGNORECASE), name
