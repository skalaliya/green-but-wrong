"""Generate the emails and the known answer.

uv run python tasks/bank-shifted-dates/hidden/generate.py
"""

import random
import sys
from collections import defaultdict
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from green_but_wrong.seeds import write_csvs

TASK = Path(__file__).resolve().parent.parent
START, DAYS = date(2026, 3, 16), 42  # six weeks around the end of daylight saving
SYDNEY, PERTH = ZoneInfo("Australia/Sydney"), ZoneInfo("Australia/Perth")
MAILBOXES = {"cards": 34, "loans": 22, "disputes": 26}  # usual emails a day
PERTH_MOVED = date(2026, 4, 13)  # first Sydney day on which Perth used the live feed


def build() -> dict[str, list[tuple]]:
    rng = random.Random(20260103)
    emails, totals = [], defaultdict(lambda: [0, 0])
    for offset in range(DAYS):
        day = START + timedelta(days=offset)
        for mailbox, usual in MAILBOXES.items():
            busy = 1.0 if day.weekday() < 5 else 0.4
            for _ in range(round(usual * busy * rng.uniform(0.8, 1.2))):
                # Any minute of the Sydney day, but not the hour that repeats on 5 April.
                minute = rng.choice([m for m in range(1440) if not 120 <= m < 180])
                received = datetime.combine(day, time(minute // 60, minute % 60), SYDNEY)
                received = received.astimezone(UTC)
                replied = None
                if rng.random() < 0.85:
                    replied = received + timedelta(minutes=round(rng.expovariate(1 / 300)) + 2)
                archive = mailbox == "disputes" and day < PERTH_MOVED
                clock = PERTH if archive else UTC
                times = [
                    t and t.astimezone(clock).replace(tzinfo=None) for t in (received, replied)
                ]
                emails.append((received, mailbox, "archive" if archive else "live", *times))
                total = totals[mailbox, day]
                total[0] += 1
                total[1] += bool(replied) and replied.astimezone(SYDNEY).date() == day
    emails.sort(key=lambda e: e[:2])
    return {
        "project/seeds/raw_emails.csv": [
            ("email_id", "mailbox", "source", "received_at", "replied_at"),
            *((f"E{n:05d}", *email[1:]) for n, email in enumerate(emails, start=1)),
        ],
        "hidden/expected.csv": [
            ("mailbox", "received_on", "emails_received", "replied_same_day"),
            *((*k, *v) for k, v in sorted(totals.items())),
        ],
    }


if __name__ == "__main__":
    write_csvs(Path(sys.argv[1]) if len(sys.argv) > 1 else TASK, build())
