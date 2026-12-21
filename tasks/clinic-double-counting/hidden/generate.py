"""Generate the clinic seeds and the known answer.

The answer is worked out here in plain Python from the billing rules, not with
the SQL that the reference fix uses, so the two can disagree if either is wrong.

    python tasks/clinic-double-counting/hidden/generate.py
"""

import csv
import random
import sys
from collections import defaultdict
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

TASK = Path(__file__).resolve().parent.parent
START, DAYS = date(2026, 1, 1), 90
CLINICS = ["CL01", "CL02", "CL03", "CL04"]
SERVICES = {"CONSULT": "95.00", "XRAY": "140.00", "MRI": "420.00", "PHYSIO": "88.50"}

# (clinician, specialty, valid_from, valid_to): three clinicians changed specialty.
CLINICIANS = [(f"DR{n:02d}", "general", date(2024, 1, 1), None) for n in range(1, 10)] + [
    ("DR10", "general", date(2024, 1, 1), date(2026, 2, 8)),
    ("DR10", "sports medicine", date(2026, 2, 9), None),
    ("DR11", "general", date(2023, 5, 1), date(2025, 6, 30)),
    ("DR11", "orthopaedics", date(2025, 7, 1), None),
    ("DR12", "orthopaedics", date(2024, 1, 1), date(2026, 3, 1)),
    ("DR12", "podiatry", date(2026, 3, 2), None),
]
# (contract, payer, rate, signed_on, starts_on, ends_on): P2 and P5 renewed early,
# so the old and new contracts are both in force for about a week.
CONTRACTS = [
    ("C1", "P1", "0.90", date(2024, 11, 4), date(2025, 1, 1), None),
    ("C2", "P2", "0.82", date(2024, 12, 2), date(2025, 1, 1), date(2026, 2, 28)),
    ("C3", "P2", "0.78", date(2026, 1, 20), date(2026, 2, 23), None),
    ("C4", "P3", "1.00", date(2024, 10, 9), date(2025, 1, 1), None),
    ("C5", "P4", "0.75", date(2025, 3, 3), date(2025, 4, 1), None),
    ("C6", "P5", "0.88", date(2025, 2, 10), date(2025, 3, 1), date(2026, 3, 31)),
    ("C7", "P5", "0.91", date(2026, 2, 24), date(2026, 3, 23), None),
]


def rate_for(payer: str, day: date) -> Decimal:
    live = [c for c in CONTRACTS if c[1] == payer and c[4] <= day <= (c[5] or date.max)]
    return Decimal(max(live, key=lambda c: c[3])[2])


def build() -> dict[str, list[tuple]]:
    rng = random.Random(20260101)
    invoices, lines = [], []
    totals = defaultdict(lambda: [0, Decimal(0), Decimal(0)])
    for n in range(1, 1801):
        invoice_id = f"INV{n:05d}"
        clinic = rng.choice(CLINICS)
        clinician = f"DR{rng.randint(1, 12):02d}"
        payer = f"P{rng.randint(1, 5)}"
        day = START + timedelta(days=rng.randrange(DAYS))
        invoices.append((invoice_id, clinic, clinician, payer, day))
        services = rng.sample(sorted(SERVICES), rng.randint(1, 3))
        if rng.random() < 0.08:
            services.append(services[0])  # both sides treated: a real second charge
        for line_no, service in enumerate(services, start=1):
            amount = Decimal(SERVICES[service])
            lines.append((invoice_id, line_no, service, amount))
            total = totals[clinic, day.replace(day=1)]
            total[0] += 1
            total[1] += amount
            total[2] += (amount * rate_for(payer, day)).quantize(Decimal("0.01"), ROUND_HALF_UP)
    header = ("clinic_id", "revenue_month", "invoice_lines", "gross_revenue", "net_revenue")
    return {
        "project/seeds/raw_invoices.csv": [
            ("invoice_id", "clinic_id", "clinician_id", "payer_id", "service_date"),
            *invoices,
        ],
        "project/seeds/raw_invoice_lines.csv": [
            ("invoice_id", "line_no", "service_code", "amount"),
            *lines,
        ],
        "project/seeds/raw_clinicians.csv": [
            ("clinician_id", "specialty", "valid_from", "valid_to"),
            *CLINICIANS,
        ],
        "project/seeds/raw_payer_contracts.csv": [
            ("contract_id", "payer_id", "rate", "signed_on", "starts_on", "ends_on"),
            *CONTRACTS,
        ],
        "hidden/expected.csv": [header, *((*k, *v) for k, v in sorted(totals.items()))],
    }


def main(out: Path) -> None:
    for name, rows in build().items():
        path = out / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", newline="") as f:
            csv.writer(f, lineterminator="\n").writerows(rows)


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else TASK)
