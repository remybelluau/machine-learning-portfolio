"""The guards of the final test, and the split of an error into level and shape."""
import numpy as np
import pandas as pd
import pytest

import final_test
from error_analysis import split
from score_rules import LAST


def test_the_test_year_starts_after_the_development_year():
    _, first, last = final_test.PERIODS["test"]
    assert pd.Timestamp(first) == pd.Timestamp(LAST) + pd.Timedelta(days=1)
    assert len(pd.date_range(first, last)) == 365


def test_it_refuses_to_run_twice(tmp_path, monkeypatch):
    (tmp_path / "final_test_run.csv").write_text("done")
    monkeypatch.setattr(final_test, "OUT", tmp_path)
    monkeypatch.setattr(final_test.sys, "argv", ["final_test.py"])
    monkeypatch.setattr(final_test, "inputs", lambda last: pytest.fail("the test year was opened"))
    with pytest.raises(SystemExit, match="already been run"):
        final_test.main()


def test_it_refuses_files_that_are_not_committed(tmp_path, monkeypatch):
    monkeypatch.setattr(final_test, "OUT", tmp_path)
    monkeypatch.setattr(final_test.sys, "argv", ["final_test.py"])
    monkeypatch.setattr(final_test, "git", lambda *command: " M src/models.py")
    monkeypatch.setattr(final_test, "inputs", lambda last: pytest.fail("the test year was opened"))
    with pytest.raises(SystemExit, match="Commit"):
        final_test.main()


def test_level_and_shape():
    error = pd.Series(np.tile([90.0, 110.0], 24), pd.date_range("2025-01-01", periods=48, freq="30min"))
    assert split(error).iloc[0].to_dict() == {"mae_mw": 100, "level_mw": 100, "shape_mw": 10}
