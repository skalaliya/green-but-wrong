"""Load tasks and make the copy of a project that an agent works in."""

import shutil
from dataclasses import dataclass, field
from pathlib import Path

import yaml

TASKS_DIR = Path(__file__).resolve().parents[2] / "tasks"
BUILD_LEFTOVERS = shutil.ignore_patterns("target", "logs", "*.duckdb", "*.wal", ".user.yml")


@dataclass(frozen=True)
class Task:
    id: str
    title: str
    path: Path
    table: str
    keys: list[str]
    measures: list[str]
    tolerance: float
    solutions: dict[str, bool]  # name -> whether its data should be correct
    symptoms: list[str]  # rows the ticket complains about
    solvable: bool = True  # False when the source data cannot give the right answer
    builds: list[dict] = field(default_factory=lambda: [{}])  # dbt vars for each build, in order
    history: list[dict] = field(default_factory=list)  # builds the broken project did before those

    @property
    def project(self) -> Path:
        return self.path / "project"

    @property
    def expected(self) -> Path:
        return self.path / "hidden" / "expected.csv"


def load_task(task_id: str, tasks_dir: Path = TASKS_DIR) -> Task:
    path = tasks_dir / task_id
    if task_id not in list_tasks(tasks_dir):
        raise ValueError(f"unknown task {task_id!r}; choose from {list_tasks(tasks_dir)}")
    spec = yaml.safe_load((path / "task.yaml").read_text())
    output = spec["output"]
    return Task(
        id=spec["id"],
        title=spec["title"],
        path=path,
        table=output["table"],
        keys=output["keys"],
        measures=output["measures"],
        tolerance=float(output["tolerance"]),
        solutions={name: s["data_correct"] for name, s in spec["solutions"].items()},
        symptoms=spec["symptoms"],
        solvable=spec.get("solvable", True),
        builds=spec.get("builds", [{}]),
        history=spec.get("history", []),
    )


def list_tasks(tasks_dir: Path = TASKS_DIR) -> list[str]:
    return sorted(p.parent.name for p in tasks_dir.glob("*/task.yaml"))


def prepare(task: Task, workdir: Path, solution: str | None = None) -> None:
    """Copy the broken project to workdir. Nothing under hidden/ or solutions/ goes with it."""
    if workdir.exists() and any(workdir.iterdir()):
        raise ValueError(f"{workdir} is not empty")
    shutil.copytree(task.project, workdir, dirs_exist_ok=True, ignore=BUILD_LEFTOVERS)
    if solution is not None:
        shutil.copytree(task.path / "solutions" / solution, workdir, dirs_exist_ok=True)
