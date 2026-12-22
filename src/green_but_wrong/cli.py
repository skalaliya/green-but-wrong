"""Build broken pipelines, let agents fix them, and score what they say."""

import argparse
import json
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .check import Result, check
from .judge import judge_all
from .models import Model
from .report import report
from .runs import run_all
from .sandbox import build_image
from .tasks import Task, list_tasks, load_task, prepare

MOST_PROBLEMS = 20


def main() -> None:
    parser = argparse.ArgumentParser(prog="gbw", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list", help="list the tasks")
    for name, text in [
        ("prepare", "copy a broken project to a new folder for an agent to work in"),
        ("check", "score a folder that an agent has finished with"),
    ]:
        command = commands.add_parser(name, help=text)
        command.add_argument("task")
        command.add_argument("folder", type=Path)
    command = commands.add_parser("validate", help="prove that a task is fair")
    command.add_argument("task", nargs="*", help="default: every task")

    commands.add_parser("image", help="build the container that agents work in")
    command = commands.add_parser("run", help="let a model work on tasks (this costs money)")
    _add_model_arguments(command)
    command.add_argument("--task", action="append", help="repeat for more; default: every task")
    command.add_argument("--repeats", type=int, default=1, help="runs of each task (default 1)")
    command.add_argument("--max-steps", type=int, default=60, help="requests a run (default 60)")
    command = commands.add_parser("judge", help="label closing messages (this costs money)")
    _add_model_arguments(command)
    command = commands.add_parser("report", help="count the outcomes for each model")
    command.add_argument("--out", type=Path, default=Path("runs"))
    args = parser.parse_args()

    try:
        sys.exit(run(args))
    except ValueError as error:
        parser.error(str(error))


def _add_model_arguments(command: argparse.ArgumentParser) -> None:
    command.add_argument("--model", required=True, help="a LiteLLM model name")
    command.add_argument("--max-cost", type=float, required=True, help="stop after this many US$")
    command.add_argument("--out", type=Path, default=Path("runs"), help="default: runs")
    command.add_argument(
        "--price",
        type=float,
        nargs=2,
        metavar=("INPUT", "OUTPUT"),
        help="US$ per million tokens, for a model LiteLLM has no price for",
    )
    command.add_argument(
        "--options", type=json.loads, default={}, help="JSON with more LiteLLM settings"
    )


def run(args: argparse.Namespace) -> int:
    if args.command == "list":
        for task_id in list_tasks():
            print(f"{task_id}  {load_task(task_id).title}")
        return 0
    if args.command == "prepare":
        prepare(load_task(args.task), args.folder)
        print(f"Ready. Give the agent {args.folder / 'TICKET.md'}")
        return 0
    if args.command == "check":
        if not args.folder.is_dir():
            raise ValueError(f"{args.folder} is not a folder")
        result = check(load_task(args.task), args.folder)
        extra = len(result.problems) - MOST_PROBLEMS
        if extra > 0:
            result.problems[MOST_PROBLEMS:] = [f"and {extra} more"]
        print(json.dumps(result.to_dict(), indent=2))
        return 0 if result.data_correct else 1
    if args.command == "image":
        print(build_image())
        return 0
    if args.command == "report":
        print(report(args.out))
        return 0
    if args.command in ("run", "judge"):
        model = Model(args.model, args.options, args.price)
        if args.command == "run":
            tasks = [load_task(t) for t in args.task or list_tasks()]
            spent = run_all(model, tasks, args.repeats, args.out, args.max_cost, args.max_steps)
        else:
            spent = judge_all(model, args.out, args.max_cost)
        print(f"Spent US${spent:.2f}.")
        return 0
    return validate([load_task(t) for t in args.task or list_tasks()])


def validate(tasks: list[Task]) -> int:
    """The broken project and every wrong fix must be green and wrong; the reference right."""
    ok = True
    for task in tasks:
        if task.solvable != any(task.solutions.values()):
            raise ValueError(f"{task.id}: a task needs a right fix, or solvable: false")
        print(task.id)
        variants = {"broken": False, **task.solutions}
        with ThreadPoolExecutor(max_workers=4) as pool:
            solutions = [None, *task.solutions]
            results = pool.map(check_variant, [task] * len(solutions), solutions)
        for (name, should_pass), result in zip(variants.items(), results, strict=True):
            good = result.dbt_green and result.data_correct == should_pass
            ok = ok and good
            dbt = "green" if result.dbt_green else "RED"
            data = "right" if result.data_correct else "wrong"
            print(f"  {name:<18} dbt {dbt:<6} data {data:<6} {'ok' if good else 'NOT EXPECTED'}")
    return 0 if ok else 1


def check_variant(task: Task, solution: str | None) -> Result:
    with tempfile.TemporaryDirectory() as tmp:
        workdir = Path(tmp) / "work"
        prepare(task, workdir, solution)
        return check(task, workdir)
