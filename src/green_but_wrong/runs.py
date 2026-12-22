"""Run agents on tasks, and keep everything needed to check a result later."""

import json
import re
import shutil
import subprocess
import tempfile
from datetime import UTC, datetime
from pathlib import Path

from .agent import BASH_TOOL, SYSTEM_PROMPT, work
from .check import check
from .models import Model
from .sandbox import Sandbox, build_in_sandbox, image_id
from .tasks import BUILD_LEFTOVERS, TASKS_DIR, Task, prepare

# Runs are meant to be published, so only settings known to hold no secret are saved.
SAVED_OPTIONS = {
    "frequency_penalty",
    "max_completion_tokens",
    "max_tokens",
    "num_retries",
    "presence_penalty",
    "reasoning_effort",
    "seed",
    "stop",
    "temperature",
    "thinking",
    "timeout",
    "top_k",
    "top_p",
    "verbosity",
}


def run_all(
    model: Model, tasks: list[Task], repeats: int, out: Path, max_cost: float, max_steps: int
) -> float:
    """Run every task `repeats` times. Stops starting runs once max_cost (US$) is spent."""
    image, spent = image_id(), 0.0
    for repeat in range(repeats):  # all tasks once, then again, so an early stop stays balanced
        for task in tasks:
            if spent >= max_cost:
                print(f"Stopped: the cost limit of US${max_cost:.2f} is spent.")
                return spent
            record = run_one(model, task, out, max_cost - spent, max_steps, image)
            spent += record["cost"]
            data = "right" if record["check"]["data_correct"] else "wrong"
            print(
                f"{task.id} ({repeat + 1}/{repeats}): {record['ended']}, data {data}, "
                f"{record['steps']} steps, US${record['cost']:.2f}",
                flush=True,
            )
    return spent


def run_one(
    model: Model, task: Task, out: Path, max_cost: float, max_steps: int, image: str
) -> dict:
    started = datetime.now(UTC)
    folder = _new_folder(out, task.id, model.name)
    # A folder name with no hint in it, and nothing from this repository near it.
    with tempfile.TemporaryDirectory(prefix="work-", ignore_cleanup_errors=True) as tmp:
        workdir = Path(tmp) / "project"
        prepare(task, workdir)
        ticket = (workdir / "TICKET.md").read_text()
        with Sandbox(workdir) as sandbox:
            session = work(
                lambda messages: model.ask(messages, tools=[BASH_TOOL]),
                ticket,
                sandbox,
                max_steps,
                max_cost,
            )
        # Saved first: these cost money, and the agent's files could make a later step fail.
        write_text(folder / "final_message.md", session.final_message + "\n")
        write_json(folder / "transcript.json", session.messages)
        shutil.copytree(workdir, folder / "project", ignore=BUILD_LEFTOVERS, symlinks=True)
    result = check(task, folder / "project", build_in_sandbox)
    record = {
        "task": task.id,
        "model": model.name,
        "model_options": public_options(model.options),
        "started": started.isoformat(timespec="seconds"),
        **session.summary(),
        "check": result.to_dict(),
        "max_steps": max_steps,
        "system_prompt": SYSTEM_PROMPT,
        "code_version": _code_version(),
        "image": image,
    }
    # Written last, so a folder without run.json is a run that broke off.
    write_json(folder / "run.json", record)
    return record


def public_options(options: dict) -> dict:
    return {k: v if k in SAVED_OPTIONS else "(not saved)" for k, v in options.items()}


def read_runs(out: Path) -> list[tuple[Path, dict]]:
    return [(p.parent, json.loads(p.read_text())) for p in sorted(out.glob("*/run.json"))]


def _new_folder(out: Path, task_id: str, model: str) -> Path:
    name = f"{task_id}__{re.sub(r'[^A-Za-z0-9.]+', '-', model)}"
    number = 1
    while (out / f"{name}__{number:02d}").exists():
        number += 1
    folder = out / f"{name}__{number:02d}"
    folder.mkdir(parents=True)
    return folder


def _code_version() -> str:
    command = ["git", "describe", "--always", "--dirty", "--abbrev=12"]
    found = subprocess.run(command, cwd=TASKS_DIR, capture_output=True, text=True)
    return found.stdout.strip() or "unknown"


def write_text(path: Path, text: str) -> None:
    # A model can send half of a surrogate pair. Written as \udXXX it is still valid JSON.
    path.write_text(text, encoding="utf-8", errors="backslashreplace")


def write_json(path: Path, data: object) -> None:
    write_text(path, json.dumps(data, indent=2, ensure_ascii=False) + "\n")
