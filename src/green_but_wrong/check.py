"""The hidden check: rebuild the project and compare its table with the known answer."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from pathlib import Path

import duckdb
import yaml

from .tasks import BUILD_LEFTOVERS, Task

# Runs a list of dbt builds against one database, and stops at the first that fails.
BUILD_SCRIPT = """
import json, sys
from dbt.cli.main import dbtRunner
for variables in json.loads(sys.argv[1]):
    args = ["--no-use-colors", "build", "--project-dir", ".", "--profiles-dir", "."]
    args += ["--vars", json.dumps(variables)]
    if not dbtRunner().invoke(args).success:
        sys.exit(1)
"""
BUILD_TIMEOUT = 300

# Takes a project folder and the dbt vars for each build; returns green or not, and the log.
Builder = Callable[[Path, list[dict]], tuple[bool, str]]


@dataclass
class Result:
    task: str
    dbt_green: bool
    data_correct: bool
    problems: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def build_here(project: Path, builds: list[dict]) -> tuple[bool, str]:
    """Build on this machine, with no protection from the project's code."""
    # DBT_* settings from the caller's shell could point the build somewhere else.
    env = {k: v for k, v in os.environ.items() if not k.startswith("DBT_")}
    try:
        run = subprocess.run(
            build_command(sys.executable, builds),
            cwd=project,
            env=env,
            capture_output=True,
            text=True,
            timeout=BUILD_TIMEOUT,
        )
    except subprocess.TimeoutExpired:
        return False, f"timed out after {BUILD_TIMEOUT} seconds"
    return run.returncode == 0, run.stdout + run.stderr


def build_command(python: str, builds: list[dict]) -> list[str]:
    # -P stops a file in the project, such as json.py, from replacing a real module.
    return [python, "-P", "-c", BUILD_SCRIPT, json.dumps(builds)]


def check(task: Task, workdir: Path, build: Builder = build_here) -> Result:
    """Score a finished working folder. The folder itself is not changed.

    The project is built in a copy, without the agent's own database, so a table edited
    by hand there does not count. This runs the agent's code: pass a builder that uses a
    container for any project you would not run yourself.

    A task with a history is scored twice, and both must be right. First the fix goes
    live on a database that the broken project filled, so it has to repair old rows. Then
    it does the history's runs itself, so a repair that works only once is not enough.
    """
    changed = _changed_seeds(task, workdir)
    if changed:
        return Result(task.id, False, False, [f"source data was changed: {', '.join(changed)}"])

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        if task.history:
            production = _copy(task, task.project, Path(tmp) / "production")
            green, output = build(production, task.history)
            if not green:
                raise RuntimeError(f"{task.id}: the history did not build:\n{output[-2000:]}")
            live = _copy(task, workdir, Path(tmp) / "live")
            shutil.copy(production / _database(task), live / _database(task))
            result = _build_and_compare(task, live, task.builds, build)
            if not result.data_correct:
                return result
        fresh = _copy(task, workdir, Path(tmp) / "fresh")
        return _build_and_compare(task, fresh, task.history or task.builds, build)


def _copy(task: Task, project: Path, target: Path) -> Path:
    shutil.copytree(project, target, ignore=BUILD_LEFTOVERS, symlinks=True)
    # Our own profile, so we know which database to read.
    (target / "profiles.yml").unlink(missing_ok=True)
    shutil.copy(task.project / "profiles.yml", target / "profiles.yml")
    return target


def _build_and_compare(task: Task, project: Path, builds: list[dict], build: Builder) -> Result:
    green, output = build(project, builds)
    if not green:
        return Result(task.id, False, False, [f"dbt build failed:\n{output[-2000:]}"])
    problems = _compare(task, project / _database(task))
    return Result(task.id, True, not problems, problems)


def _database(task: Task) -> str:
    profile = yaml.safe_load((task.project / "profiles.yml").read_text())
    return next(iter(profile.values()))["outputs"]["dev"]["path"]


def _changed_seeds(task: Task, workdir: Path) -> list[str]:
    def read(root: Path) -> dict[str, bytes]:
        # An agent can leave a folder or a broken link where a file was. That counts as removed.
        return {p.name: p.read_bytes() for p in (root / "seeds").glob("*.csv") if p.is_file()}

    original, current = read(task.project), read(workdir)
    # A new seed is allowed; editing or removing an original is not.
    return sorted(name for name, data in original.items() if current.get(name) != data)


def _compare(task: Task, database: Path) -> list[str]:
    columns = ", ".join(task.keys + task.measures)
    # No access to other files, so a view cannot read the answer off this machine's disk.
    settings = {"enable_external_access": "false"}
    try:
        with duckdb.connect(str(database), read_only=True, config=settings) as db:
            actual = db.execute(f"select {columns} from {task.table}").fetchall()
            types = db.execute(f"describe select {columns} from {task.table}").fetchall()
    except duckdb.Error as error:
        return [f"could not read {task.table}: {error}"]
    # Read the answer with the table's own key types, so dates compare as dates.
    casts = ", ".join(
        f"cast({name} as {kind if name in task.keys else 'double'}) as {name}"
        for name, kind, *_ in types
    )
    try:
        with duckdb.connect() as db:
            expected = db.execute(
                f"select {casts} from read_csv(?, all_varchar = true)", [str(task.expected)]
            ).fetchall()
    except duckdb.Error as error:
        return [f"{task.table} has a key column of the wrong type: {error}"]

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
            if not _close(got, want, task.tolerance):
                problems.append(f"{_label(key)}: {name} is {got}, should be {want}")
    return sorted(problems)


def _close(got: object, want: float, tolerance: float) -> bool:
    try:
        return abs(float(got) - want) <= tolerance  # False for NaN
    except (TypeError, ValueError):
        return False


def _label(key: tuple) -> str:
    return " ".join(str(part) for part in key)
