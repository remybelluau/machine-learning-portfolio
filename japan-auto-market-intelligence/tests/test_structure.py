"""Folders, links and figures of the documentation."""

import re

import pandas as pd
import pytest

import config


@pytest.mark.parametrize(
    "folder",
    [config.RAW_DIR, config.PROCESSED_DIR, config.SQL_DIR, config.DASHBOARD_DIR],
)
def test_folder_exists(folder):
    assert folder.is_dir()


@pytest.mark.parametrize("page", ["README.md", "docs/what_this_tool_tells_a_sales_team.md", "dashboard/GUIDE_POWER_BI.md"])
def test_links_of_the_documentation_work(page):
    path = config.PROJECT_DIR / page
    for link in re.findall(r"\]\(([^)#]+)(?:#[^)]*)?\)", path.read_text(encoding="utf-8")):
        assert link.startswith("https://") or (path.parent / link).resolve().exists(), link


def test_readme_quotes_the_current_results():
    """The main figures of the README must follow the data after a monthly update."""
    readme = (config.PROJECT_DIR / "README.md").read_text(encoding="utf-8")
    table = pd.read_csv(config.CPOWER_FILE, parse_dates=["last_known_month", "month"])
    table = table[table["month"] <= table["last_known_month"] + pd.DateOffset(months=12)]
    central = table.query("volume_scenario == 'central' and electrification_scenario == 'central'")
    tanks = central.groupby("product")["units"].sum()
    assert f"{tanks['Fuel tank'] / 1e6:.1f} million standard tanks" in readme
    assert f"{round(tanks['Pressurised fuel tank'], -3):,} pressurised tanks" in readme
    scores = pd.read_csv(config.SCORES_FILE).query("block == 'test' and chosen").iloc[0]
    assert f"**{scores['mape']:.1f}%** | **{scores['error_12_months_pct']:.1f}%**" in readme
