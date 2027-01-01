"""Wait until 9:05 in Japan, then let the daily forecast start.

    python src/wait_for_nine.py

GitHub starts scheduled tasks when it has room. In December 2026 the monthly task of this repository started 5.7 to 10.7
hours late (13 runs). So the daily task is planned the evening before, starts during the night, and waits here.
A GitHub task cannot last more than 6 hours: a run that starts too early does not wait and leaves the job to a later one.
"""
import time
from datetime import datetime, timedelta, timezone

JAPAN = timezone(timedelta(hours=9))  # no summer time
START = timedelta(hours=9, minutes=5)
LONGEST = timedelta(hours=4, minutes=45)


def seconds_to_wait(now: datetime) -> float:
    now = now.astimezone(JAPAN)
    wait = now.replace(hour=0, minute=0, second=0, microsecond=0) + START - now
    return wait.total_seconds() if timedelta(0) < wait <= LONGEST else 0


if __name__ == "__main__":
    seconds = seconds_to_wait(datetime.now(JAPAN))
    print(f"{datetime.now(JAPAN):%H:%M} in Japan: {seconds / 60:.0f} minutes to wait", flush=True)
    time.sleep(seconds)
