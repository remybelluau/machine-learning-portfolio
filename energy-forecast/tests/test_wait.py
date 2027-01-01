"""The scheduled run starts during the night and waits for 9:05 in Japan, but never longer than GitHub allows."""
import re
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from wait_for_nine import JAPAN, LONGEST, seconds_to_wait

WORKFLOW = Path(__file__).resolve().parents[2] / ".github" / "workflows" / "energy-daily.yml"


@pytest.mark.parametrize("clock, minutes", [
    ("04:19", 0),  # more than 4 h 45 to wait: this run does not wait, a later one will
    ("04:20", 285), ("09:04", 1), ("09:05", 0), ("09:06", 0), ("15:00", 0), ("23:59", 0)])
def test_wait_until_five_past_nine(clock, minutes):
    now = datetime.fromisoformat(f"2027-01-02 {clock}").replace(tzinfo=JAPAN)
    assert seconds_to_wait(now) == minutes * 60


def test_the_clock_of_the_computer_does_not_matter():
    assert seconds_to_wait(datetime.fromisoformat("2027-01-01T23:05:00+00:00")) == 3600  # 8:05 in Japan


def test_the_wait_fits_in_the_time_limit():
    limit = int(re.search(r"timeout-minutes: (\d+)", WORKFLOW.read_text(encoding="utf-8")).group(1))
    assert LONGEST + timedelta(minutes=60) <= timedelta(minutes=limit) < timedelta(hours=6)
