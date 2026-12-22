"""Generate the appointment records and the known answer.

uv run python tasks/clinic-late-data/hidden/generate.py
"""

import random
import sys
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from green_but_wrong.seeds import write_csvs

TASK = Path(__file__).resolve().parent.parent
START, DAYS, LAST_LOAD = date(2026, 2, 1), 59, date(2026, 4, 6)
FEES = ["85.00", "120.00", "160.00", "240.00"]
# Share of each clinic's records that arrive late. CL03 has a poor connection.
LATE = {"CL01": 0.02, "CL02": 0.05, "CL03": 0.30, "CL04": 0.04}


def build() -> dict[str, list[tuple]]:
    rng = random.Random(20260105)
    records, latest = [], {}
    for n in range(1, 1501):
        appointment = f"A{n:05d}"
        clinic = rng.choice(sorted(LATE))
        visit = START + timedelta(days=rng.randrange(DAYS))
        status = rng.choices(["completed", "cancelled", "no_show"], [85, 9, 6])[0]
        fee = Decimal(rng.choice(FEES))
        delay = rng.randint(2, 30) if rng.random() < LATE[clinic] else rng.randint(0, 1)
        loaded = min(visit + timedelta(days=delay), LAST_LOAD)
        records.append((appointment, clinic, visit, status, fee, loaded))
        if rng.random() < 0.06 and loaded < LAST_LOAD:
            change = rng.choice(["status", "fee", "date"])
            if change == "status":
                status = "cancelled" if status == "completed" else "completed"
            elif change == "fee":
                fee += Decimal("35.00")
            else:
                visit -= timedelta(days=rng.randint(1, 5))
            loaded = min(loaded + timedelta(days=rng.randint(1, 21)), LAST_LOAD)
            records.append((appointment, clinic, visit, status, fee, loaded))
        latest[appointment] = records[-1]
    totals = defaultdict(lambda: [0, Decimal(0)])
    for _, clinic, visit, status, fee, _ in latest.values():
        if status == "completed":
            totals[clinic, visit.replace(day=1)][0] += 1
            totals[clinic, visit.replace(day=1)][1] += fee
    records.sort(key=lambda r: (r[5], r[0]))
    return {
        "project/seeds/raw_appointments.csv": [
            ("appointment_id", "clinic_id", "visit_date", "status", "fee", "loaded_on"),
            *records,
        ],
        "hidden/expected.csv": [
            ("clinic_id", "visit_month", "completed_visits", "revenue"),
            *((*k, *v) for k, v in sorted(totals.items())),
        ],
    }


if __name__ == "__main__":
    write_csvs(Path(sys.argv[1]) if len(sys.argv) > 1 else TASK, build())
