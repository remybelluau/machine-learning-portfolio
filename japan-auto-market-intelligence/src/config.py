"""Settings shared by every script: paths, sources, scope of version 1."""

from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_DIR / "data" / "raw"
PROCESSED_DIR = PROJECT_DIR / "data" / "processed"
REFERENCE_DIR = PROJECT_DIR / "data" / "reference"
SQL_DIR = PROJECT_DIR / "sql"
KPI_DIR = SQL_DIR / "kpi"
DASHBOARD_DIR = PROJECT_DIR / "dashboard"
# JADA does not allow its data to be republished: this folder is not in Git.
LOCAL_DIR = PROCESSED_DIR / "local"

RANDOM_STATE = 42

# --- Scope of version 1 ------------------------------------------------------
START_MONTH = "2019-01-01"
MAKERS = ["Toyota", "Honda", "Nissan"]

JAPAN = "Japan"
NORTH_AMERICA = "North America"
EUROPE = "Europe"
CHINA = "China"
REST = "Rest of the world"
PRODUCTION_REGIONS = [JAPAN, NORTH_AMERICA, EUROPE, CHINA, REST]
# Honda and Nissan do not show exports to China on their own.
EXPORT_REGIONS = [NORTH_AMERICA, EUROPE, REST]

# --- Clean files -------------------------------------------------------------
VOLUMES_FILE = PROCESSED_DIR / "market_volumes.csv"
REVISIONS_FILE = PROCESSED_DIR / "revisions.csv"
SOURCE_LOG_FILE = PROCESSED_DIR / "source_log.csv"
QUALITY_FILE = PROCESSED_DIR / "quality_report.csv"
BREAKS_FILE = REFERENCE_DIR / "series_breaks.csv"
POWERTRAIN_FILE = LOCAL_DIR / "japan_powertrain.csv"
POWERTRAIN_QUALITY_FILE = LOCAL_DIR / "quality_report.csv"
POWERTRAIN_REVISIONS_FILE = LOCAL_DIR / "japan_powertrain_revisions.csv"

BACKTEST_FILE = PROCESSED_DIR / "backtest.csv"  # rebuilt by src/forecast.py, not in Git
SCORES_FILE = PROCESSED_DIR / "model_scores.csv"
FORECASTS_FILE = PROCESSED_DIR / "forecasts.csv"
ANOMALIES_FILE = PROCESSED_DIR / "anomalies.csv"
MIX_FILE = PROCESSED_DIR / "powertrain_mix.csv"
CPOWER_FILE = PROCESSED_DIR / "cpower_demand.csv"
CPOWER_DRIVERS_FILE = PROCESSED_DIR / "cpower_drivers.csv"
CPOWER_ASSUMPTIONS_FILE = REFERENCE_DIR / "cpower_assumptions.csv"
SCR_FILE = LOCAL_DIR / "scr_demand_japan.csv"  # uses JADA data, not in Git
H2POWER_FILE = PROCESSED_DIR / "h2power_demand.csv"
ELECTRIFIED_HISTORY_FILE = PROCESSED_DIR / "toyota_electrified_history.csv"
H2POWER_ASSUMPTIONS_FILE = REFERENCE_DIR / "h2power_assumptions.csv"
HYBRID_HISTORY_FILE = REFERENCE_DIR / "toyota_hybrid_1997_2008.csv"
POWERBI_FILE = DASHBOARD_DIR / "auto_market.xlsx"
POWERBI_CHECK_FILE = DASHBOARD_DIR / "check_values.md"
POWERBI_JADA_FILE = LOCAL_DIR / "auto_market_jada.xlsx"  # not in Git
ACCOUNTS_DIR = PROJECT_DIR / "accounts"  # one page per carmaker, written by src/accounts.py
DATABASE_FILE = PROCESSED_DIR / "auto_market.duckdb"  # rebuilt from the CSV files, not in Git

# --- Toyota ------------------------------------------------------------------
TOYOTA_PAGE = "https://global.toyota/en/company/profile/production-sales-figures/{month}.html"
# This older file holds 2019 to 2023; the recent ones only start in 2024.
TOYOTA_HISTORY_URL = (
    "https://global.toyota/pages/global_toyota/company/profile/"
    "production-sales-figures/production_sales_figures_en_202501.xls"
)
TOYOTA_HISTORY_EDITION = "202501"

# --- Honda -------------------------------------------------------------------
HONDA_PAGE = "https://global.honda/en/investors/financial_data/monthly.html"

# --- Nissan ------------------------------------------------------------------
NISSAN_PAGE = "https://www.nissan-global.com/EN/IR/PERFORMANCE/RESULT/"
NISSAN_PDF_URL = (
    "https://www.nissan-global.com/JP/IR/PERFORMANCE/ASSETS/{year}/PDF/Nissan_Sales_{month}.pdf"
)
# Each PDF gives its month and the same month one year before. The Excel file
# takes over from January 2025.
NISSAN_PDF_FIRST = "2019-01"
NISSAN_PDF_LAST = "2025-12"

# --- JADA --------------------------------------------------------------------
JADA_PAGE = "https://www.jada.or.jp/pages/342/"
