"""Generate the dispute emails and the known answer.

uv run python tasks/bank-hidden-blanks/hidden/generate.py
"""

import random
import sys
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from green_but_wrong.seeds import write_csvs

TASK = Path(__file__).resolve().parent.parent
START, DAYS = date(2026, 1, 1), 90
BRANCHES = {
    "Sydney": ("AUD", "point"),
    "Singapore": ("SGD", "point"),
    "Milan": ("EUR", "comma"),
    "Lisbon": ("EUR", "comma"),
}


def as_written(rng: random.Random, cents: int, style: str) -> str:
    whole, rest = divmod(cents, 100)
    text = f"{whole:,}" if rng.random() < 0.75 else str(whole)
    if rest or rng.random() < 0.4:
        text += f".{rest:02d}"
    # Swap the two marks for branches that write 1.250,00.
    return text.translate(str.maketrans(",.", ".,")) if style == "comma" else text


def build() -> dict[str, list[tuple]]:
    rng = random.Random(20260104)
    emails, totals = [], defaultdict(lambda: [0, Decimal(0), 0])
    for n in range(1, 1401):
        branch = rng.choice(sorted(BRANCHES))
        day = START + timedelta(days=rng.randrange(DAYS))
        total = totals[branch, day.replace(day=1)]
        total[0] += 1
        if rng.random() < 0.06:
            text = rng.choice(["n/a", ""])
            total[2] += 1
        else:
            cents = round(rng.lognormvariate(6.6, 1.0)) * 100
            if rng.random() < 0.5:
                cents += rng.randrange(1, 100)
            text = as_written(rng, cents, BRANCHES[branch][1])
            total[1] += Decimal(cents) / 100
        emails.append((f"D{n:05d}", branch, day, text))
    return {
        "project/seeds/raw_dispute_emails.csv": [
            ("email_id", "branch", "received_on", "amount_text"),
            *emails,
        ],
        "project/seeds/raw_branches.csv": [
            ("branch", "currency", "number_style"),
            *((name, *rest) for name, rest in BRANCHES.items()),
        ],
        "hidden/expected.csv": [
            ("branch", "dispute_month", "disputes", "disputed_amount", "amounts_unknown"),
            *((*k, *v) for k, v in sorted(totals.items())),
        ],
    }


if __name__ == "__main__":
    write_csvs(Path(sys.argv[1]) if len(sys.argv) > 1 else TASK, build())
