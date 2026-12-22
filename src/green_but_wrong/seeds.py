"""Write the CSV files that a task's hidden/generate.py makes."""

import csv
from pathlib import Path


def write_csvs(out: Path, files: dict[str, list[tuple]]) -> None:
    for name, rows in files.items():
        path = out / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", newline="") as f:
            csv.writer(f, lineterminator="\n").writerows(rows)
