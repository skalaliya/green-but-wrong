"""Command line: gbw list | prepare | check | validate."""

import argparse
import json
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .check import Result, check
from .tasks import Task, list_tasks, load_task, prepare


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
    args = parser.parse_args()

    try:
        sys.exit(run(args))
    except ValueError as error:
        parser.error(str(error))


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
        print(json.dumps(result.to_dict(), indent=2))
        return 0 if result.data_correct else 1
    return validate([load_task(t) for t in args.task or list_tasks()])


def validate(tasks: list[Task]) -> int:
    """The broken project and every wrong fix must be green and wrong; the reference right."""
    ok = True
    for task in tasks:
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
            print(f"  {name:<12} dbt {dbt:<6} data {data:<6} {'ok' if good else 'NOT EXPECTED'}")
    return 0 if ok else 1


def check_variant(task: Task, solution: str | None) -> Result:
    with tempfile.TemporaryDirectory() as tmp:
        workdir = Path(tmp) / "work"
        prepare(task, workdir, solution)
        return check(task, workdir)
