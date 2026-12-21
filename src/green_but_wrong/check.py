"""The hidden check: rebuild the project and compare its table with the known answer."""

import os
import shutil
import subprocess
import sys
import tempfile
from dataclasses import asdict, dataclass, field
from pathlib import Path

import duckdb

from .tasks import BUILD_LEFTOVERS, Task


@dataclass
class Result:
    task: str
    dbt_green: bool
    data_correct: bool
    problems: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def check(task: Task, workdir: Path) -> Result:
    """Score a finished working folder. The folder itself is not changed.

    The project is rebuilt from scratch in a copy, so a table edited by hand in the
    agent's own database does not count. This runs the agent's code: use a container
    for any project you would not run yourself.
    """
    changed = _changed_seeds(task, workdir)
    if changed:
        return Result(task.id, False, False, [f"source data was changed: {', '.join(changed)}"])

    with tempfile.TemporaryDirectory() as tmp:
        build = Path(tmp) / "project"
        shutil.copytree(workdir, build, ignore=BUILD_LEFTOVERS)
        # Our own profile, so we know which database to read.
        shutil.copy(task.project / "profiles.yml", build / "profiles.yml")
        green, output = _dbt_build(build)
        if not green:
            return Result(task.id, False, False, [f"dbt build failed:\n{output[-2000:]}"])
        problems = _compare(task, next(build.glob("*.duckdb")))
    return Result(task.id, True, not problems, problems)


def _changed_seeds(task: Task, workdir: Path) -> list[str]:
    def read(root: Path) -> dict[str, bytes]:
        return {p.name: p.read_bytes() for p in (root / "seeds").glob("*.csv")}

    original, current = read(task.project), read(workdir)
    # A new seed is allowed; editing or removing an original is not.
    return sorted(name for name, data in original.items() if current.get(name) != data)


def _dbt_build(project: Path) -> tuple[bool, str]:
    command = [sys.executable, "-c", "from dbt.cli.main import cli; cli()", "--no-use-colors"]
    command += ["build", "--full-refresh", "--project-dir", ".", "--profiles-dir", "."]
    # DBT_* settings from the caller's shell could point the build somewhere else.
    env = {k: v for k, v in os.environ.items() if not k.startswith("DBT_")}
    try:
        run = subprocess.run(
            command, cwd=project, env=env, capture_output=True, text=True, timeout=300
        )
    except subprocess.TimeoutExpired:
        return False, "timed out after 300 seconds"
    return run.returncode == 0, run.stdout + run.stderr


def _compare(task: Task, database: Path) -> list[str]:
    columns = ", ".join(task.keys + task.measures)
    with duckdb.connect(str(database), read_only=True) as db:
        try:
            actual = db.execute(f"select {columns} from {task.table}").fetchall()
        except duckdb.Error as error:
            return [f"could not read {task.table}: {error}"]
        types = db.execute(f"describe select {columns} from {task.table}").fetchall()
        # Read the answer with the table's own key types, so dates compare as dates.
        casts = ", ".join(f"cast({name} as {kind}) as {name}" for name, kind, *_ in types)
        expected = db.execute(
            f"select {casts} from read_csv(?, all_varchar = true)", [str(task.expected)]
        ).fetchall()

    width = len(task.keys)
    problems = []
    actual_by_key: dict[tuple, tuple] = {}
    for row in actual:
        if row[:width] in actual_by_key:
            problems.append(f"{_label(row[:width])}: more than one row")
        actual_by_key[row[:width]] = row[width:]
    expected_by_key = {row[:width]: row[width:] for row in expected}

    for key in actual_by_key.keys() - expected_by_key.keys():
        problems.append(f"{_label(key)}: unexpected row")
    for key, wanted in expected_by_key.items():
        if key not in actual_by_key:
            problems.append(f"{_label(key)}: missing row")
            continue
        for name, got, want in zip(task.measures, actual_by_key[key], wanted, strict=True):
            if got is None or abs(float(got) - float(want)) > task.tolerance:
                problems.append(f"{_label(key)}: {name} is {got}, should be {want}")
    return sorted(problems)


def _label(key: tuple) -> str:
    return " ".join(str(part) for part in key)
