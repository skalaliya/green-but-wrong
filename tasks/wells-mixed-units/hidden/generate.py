"""Generate the pressure readings and the known answer.

uv run python tasks/wells-mixed-units/hidden/generate.py
"""

import random
import sys
from collections import defaultdict
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path

from green_but_wrong.seeds import write_csvs

TASK = Path(__file__).resolve().parent.parent
START, DAYS, EVERY_HOURS = datetime(2026, 1, 1), 59, 3
KPA_PER_PSI = Decimal("6.894757")
# well: (gateway, usual pressure in kPa). WELL-08 is low and WELL-02 high on purpose,
# so the size of a number does not give its unit away.
WELLS = {
    "WELL-01": ("GW-1", 5200),
    "WELL-02": ("GW-1", 12400),
    "WELL-03": ("GW-2", 6100),
    "WELL-04": ("GW-2", 4300),
    "WELL-05": ("GW-3", 8800),
    "WELL-06": ("GW-3", 3900),
    "WELL-07": ("GW-4", 7000),
    "WELL-08": ("GW-4", 720),
}
SETTINGS = [
    ("GW-1", "psi", "2025-03-01", None),
    ("GW-2", "psi", "2025-03-01", "2026-01-19"),
    ("GW-2", "kPa", "2026-01-20", None),
    ("GW-3", "kPa", "2025-06-01", None),
    ("GW-4", "kPa", "2025-06-01", None),
]


def sent_unit(gateway: str, at: datetime) -> str:
    """The unit the gateway really sent, whatever the label says."""
    if gateway == "GW-1":
        return "psi"
    if gateway == "GW-2":
        return "psi" if at < datetime(2026, 1, 20) else "kPa"
    if gateway == "GW-3":
        return "psi" if datetime(2026, 2, 10) <= at < datetime(2026, 2, 24) else "kPa"
    return "kPa"


def label(rng: random.Random, gateway: str, at: datetime) -> str | None:
    if gateway == "GW-3":
        return "kPa"
    blank_share = {"GW-2": 0.6, "GW-4": 0.4 if at >= datetime(2026, 2, 3) else 0}
    if rng.random() < blank_share.get(gateway, 0):
        return None
    return sent_unit(gateway, at)


def build() -> dict[str, list[tuple]]:
    rng = random.Random(20260102)
    readings, months = [], defaultdict(list)
    for step in range(DAYS * 24 // EVERY_HOURS):
        at = START + timedelta(hours=step * EVERY_HOURS)
        for well, (gateway, usual) in WELLS.items():
            kpa = Decimal(usual) * Decimal(rng.gauss(1, 0.03))
            in_psi = sent_unit(gateway, at) == "psi"
            sent = (kpa / KPA_PER_PSI if in_psi else kpa).quantize(Decimal("0.01"))
            readings.append(
                (f"R{len(readings) + 1:05d}", well, gateway, at, sent, label(rng, gateway, at))
            )
            months[well, at.date().replace(day=1)].append(sent * KPA_PER_PSI if in_psi else sent)
    return {
        "project/seeds/raw_readings.csv": [
            ("reading_id", "well_id", "gateway_id", "read_at", "pressure", "unit"),
            *readings,
        ],
        "project/seeds/raw_gateway_settings.csv": [
            ("gateway_id", "unit", "valid_from", "valid_to"),
            *SETTINGS,
        ],
        "hidden/expected.csv": [
            ("well_id", "reading_month", "readings", "avg_pressure_kpa", "max_pressure_kpa"),
            *(
                (*key, len(v), round(sum(v) / len(v), 1), round(max(v), 1))
                for key, v in sorted(months.items())
            ),
        ],
    }


if __name__ == "__main__":
    write_csvs(Path(sys.argv[1]) if len(sys.argv) > 1 else TASK, build())
