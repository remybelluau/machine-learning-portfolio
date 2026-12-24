"""The readers and the assembly, on small made-up examples."""

import pandas as pd
import pytest

from build import combine
from collect_nissan import parse_pdf_text
from quality import check_jumps, check_months, check_totals
from tidy import observation, parse_month, published_total, to_units

# Same layout as a Nissan PDF, with invented figures.
PDF_TEXT = """Nissan Sales, Production & Exports Results
for April 2021
1. Retail Sales by Region <units>
Registered Vehicles 100 80 25.0%
Mini Vehicles 50 40 25.0%
Japan Total 150 120 25.0%
China*1*2 1,000 900 (*1) 11.1%
2. Global Production by Country <units>
Japan 300 0 -
U.S. 1,200 1,100 9.1%
Mexico 200 100 100.0%
U.K. 30 20 50.0%
Spain 5 4 25.0%
China*1 1,000 900 (*1) 11.1%
Others*3 40 30 33.3%
Overseas Total 2,475 2,154 14.9%
Global Production 2,775 2,154 28.8%
3. Vehicle Exports from Japan <units>
North America 60 50 20.0%
Europe 10 10 0.0%
Middle East 7 6 16.7%
Others 3 2 50.0%
Total 80 68 17.6%
*1 China sales and production including DF PV and LCV.
"""


def month(text):
    return pd.Timestamp(f"{text}-01")


def row(units, edition, when="2024-01"):
    return observation("Toyota", month(when), "production", "Japan", units, month(edition), f"file_{edition}")


@pytest.mark.parametrize(
    "label, expected",
    [("Jan.2024", "2024-01"), ("July.2024", "2024-07"), ("Sep.2025", "2025-09")],
)
def test_parse_month(label, expected):
    assert parse_month(label) == month(expected)


@pytest.mark.parametrize("label", ["FY2024", "2024", "Jan.-Jun. 2024", "Cumulative 2025", None])
def test_parse_month_ignores_other_periods(label):
    assert parse_month(label) is None


def test_to_units():
    assert to_units("―") == 0
    assert to_units(float("nan")) == 0
    assert to_units(1006.9999999999999) == 1007
    with pytest.raises(ValueError):
        to_units("n/a")


def test_nissan_pdf_reads_the_month_and_the_year_before():
    rows, totals = parse_pdf_text(PDF_TEXT, "example.pdf")
    table = pd.DataFrame(rows).set_index(["month", "indicator", "region", "vehicle_class"])["units"]
    now, before = month("2021-04"), month("2020-04")
    assert table[now, "production", "North America", "all"] == 1400
    assert table[now, "production", "China", "all"] == 1000
    assert table[before, "production", "China", "all"] == 900
    assert table[before, "production", "Japan", "all"] == 0
    assert table[now, "production", "Europe", "all"] == 35
    assert table[now, "exports", "Rest of the world", "all"] == 10
    assert table[now, "sales", "Japan", "kei"] == 50
    assert check_totals(pd.DataFrame(rows), pd.DataFrame(totals)) == []


def test_latest_edition_wins_and_revision_is_recorded():
    empty = pd.DataFrame()
    latest, revisions = combine([row(120, "2025-01"), row(100, "2024-01")], empty)
    assert latest["units"].tolist() == [120]
    assert revisions[["old_units", "new_units", "difference"]].values.tolist() == [[100, 120, 20]]


def test_months_of_the_last_run_are_kept():
    previous, _ = combine([row(100, "2024-01")], pd.DataFrame())
    latest, revisions = combine([row(90, "2024-02", when="2024-02")], previous)
    assert latest["units"].tolist() == [100, 90]
    assert revisions.empty


def test_checks_find_problems():
    rows = pd.DataFrame([row(100, "2024-01"), row(100, "2024-03", when="2024-03")])
    totals = pd.DataFrame([published_total("Toyota", month("2024-01"), "production", 150, "file_2024-01")])
    assert [finding["level"] for finding in check_totals(rows, totals)] == ["error"]
    assert "2024-02" in check_months(rows, ["maker", "region"])[0]["detail"]


def test_jump_after_a_known_shock_is_a_rebound():
    months = pd.date_range("2021-01-01", periods=36, freq="MS")
    table = pd.DataFrame({"maker": "Toyota", "indicator": "production", "region": "Japan", "month": months})
    table["units"] = 10_000
    table.loc[table["month"] == "2022-03-01", "units"] = 4_000  # shock
    breaks = pd.DataFrame([{"start": month("2022-03"), "end": month("2022-03"), "maker": "All",
                            "indicator": "all", "region": "all"}])
    keys = ["maker", "indicator", "region"]
    assert [finding["level"] for finding in check_jumps(table, keys, breaks)] == ["info"]
    assert [finding["level"] for finding in check_jumps(table, keys, breaks.iloc[0:0])] == ["warning"]
