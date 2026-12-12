"""Settings shared by every script: paths, random seed, scope of version 1."""

from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_DIR / "data" / "raw"
PROCESSED_DIR = PROJECT_DIR / "data" / "processed"
SQL_DIR = PROJECT_DIR / "sql"
DASHBOARD_DIR = PROJECT_DIR / "dashboard"

RANDOM_STATE = 42
