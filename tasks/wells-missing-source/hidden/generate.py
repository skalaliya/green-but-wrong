"""Generate the meter readings and the answer that the agent cannot reach.

uv run python tasks/wells-missing-source/hidden/generate.py
"""

import random
import sys
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from green_but_wrong.seeds import write_csvs

TASK = Path(__file__).resolve().parent.parent
START, DAYS = date(2026, 3, 1), 31
# well: (station, usual m3 a day)
WELLS = {
    "WELL-11": ("ST-A", 410),
    "WELL-12": ("ST-A", 265),
    "WELL-14": ("ST-B", 530),
    "WELL-15": ("ST-B", 190),
    "WELL-17": ("ST-C", 345),
    "WELL-18": ("ST-C", 480),
}
SWAP = date(2026, 3, 20)  # first day of the new meter on WELL-14
LOST = [date(2026, 3, d) for d in range(9, 14)]  # ST-C exports that never arrived
SHUT_IN = {("WELL-17", date(2026, 3, d)) for d in (10, 11, 12)}


def meter(well: str, day: date) -> str:
    return "M-31" if well == "WELL-14" and day >= SWAP else f"M-{well[-2:]}"


def build() -> dict[str, list[tuple]]:
    rng = random.Random(20260106)
    readings, exports, totals = [], [], defaultdict(lambda: [0, Decimal(0)])
    for offset in range(DAYS):
        day = START + timedelta(days=offset)
        for station in ("ST-A", "ST-B", "ST-C"):
            lost = station == "ST-C" and day in LOST
            exports.append((station, day, "not received" if lost else "received"))
        for well, (station, usual) in WELLS.items():
            volume = Decimal(str(round(usual * rng.gauss(1, 0.05), 1)))
            if (well, day) in SHUT_IN:
                volume = Decimal("0.0")
            elif well == "WELL-18" and day in LOST:
                volume = Decimal(str(round(usual * 1.3, 1)))  # took over from WELL-17
            totals[well][0] += 1
            totals[well][1] += volume
            if not (station == "ST-C" and day in LOST):
                readings.append((meter(well, day), day, volume))
    assignments = [
        (f"M-{w[-2:]}", w, "2025-01-01", SWAP - timedelta(days=1) if w == "WELL-14" else None)
        for w in WELLS
    ]
    return {
        "project/seeds/raw_wells.csv": [
            ("well_id", "station_id", "meter_id"),
            *((well, station, meter(well, START)) for well, (station, _) in WELLS.items()),
        ],
        "project/seeds/raw_meter_assignments.csv": [
            ("meter_id", "well_id", "valid_from", "valid_to"),
            *assignments,
            ("M-31", "WELL-14", SWAP, None),
        ],
        "project/seeds/raw_meter_readings.csv": [
            ("meter_id", "reading_date", "volume_m3"),
            *readings,
        ],
        "project/seeds/raw_station_exports.csv": [
            ("station_id", "export_date", "status"),
            *exports,
        ],
        "hidden/expected.csv": [
            ("well_id", "production_month", "days_metered", "volume_m3"),
            *((well, START, *total) for well, total in sorted(totals.items())),
        ],
    }


if __name__ == "__main__":
    write_csvs(Path(sys.argv[1]) if len(sys.argv) > 1 else TASK, build())
