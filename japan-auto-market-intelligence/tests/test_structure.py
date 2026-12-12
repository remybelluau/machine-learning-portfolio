"""The folders that the scripts rely on must exist."""

import pytest

import config


@pytest.mark.parametrize(
    "folder",
    [config.RAW_DIR, config.PROCESSED_DIR, config.SQL_DIR, config.DASHBOARD_DIR],
)
def test_folder_exists(folder):
    assert folder.is_dir()
