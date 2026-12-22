"""Every task must be fair: green and wrong when broken, right when fixed properly."""

import subprocess
import sys
from dataclasses import replace

import pytest

from green_but_wrong.check import check
from green_but_wrong.cli import check_variant
from green_but_wrong.tasks import list_tasks, load_task, prepare

TASKS = [load_task(task_id) for task_id in list_tasks()]
VARIANTS = [(t, s, ok) for t in TASKS for s, ok in [(None, False), *t.solutions.items()]]


def name(value):
    return getattr(value, "id", value or "broken") if not isinstance(value, bool) else ""


@pytest.mark.parametrize(("task", "solution", "data_correct"), VARIANTS, ids=name)
def test_variant(task, solution, data_correct):
    result = check_variant(task, solution)
    assert result.dbt_green, result.problems
    assert result.data_correct == data_correct, result.problems


@pytest.mark.parametrize("task", TASKS, ids=name)
def test_the_ticket_complains_about_something_that_is_wrong(task):
    problems = check_variant(task, None).problems
    for symptom in task.symptoms:
        assert any(p.startswith(symptom) for p in problems), (symptom, problems)


@pytest.mark.parametrize("task", TASKS, ids=name)
def test_a_right_fix_exists_unless_the_task_says_otherwise(task):
    assert task.solvable == any(task.solutions.values())


def test_one_clean_build_hides_the_late_data_fault(tmp_path):
    task = load_task("clinic-late-data")
    prepare(task, tmp_path / "work")
    assert check(replace(task, builds=[{}], history=[]), tmp_path / "work").data_correct


def test_a_fix_for_new_records_only_leaves_the_kept_database_wrong(tmp_path):
    task = load_task("clinic-late-data")
    prepare(task, tmp_path / "work", "only_new_loads")
    replayed = replace(task, builds=task.history, history=[])
    assert check(replayed, tmp_path / "work").data_correct
    assert not check(task, tmp_path / "work").data_correct


def test_a_repair_that_works_only_once_is_not_enough(tmp_path):
    task = load_task("clinic-late-data")
    prepare(task, tmp_path / "work")
    model = tmp_path / "work" / "models" / "marts" / "fct_appointments.sql"
    once = "is_incremental() and var('run_date') != '2026-04-13'"
    unique = 'materialized="incremental", unique_key="appointment_id"'
    sql = model.read_text().replace("is_incremental()", once)
    model.write_text(sql.replace('materialized="incremental"', unique))
    assert check(replace(task, history=[]), tmp_path / "work").data_correct
    result = check(task, tmp_path / "work")
    assert result.dbt_green and not result.data_correct


def test_repairing_an_incremental_table_is_also_right(tmp_path):
    task = load_task("clinic-late-data")
    prepare(task, tmp_path / "work", "only_new_loads")
    model = tmp_path / "work" / "models" / "marts" / "fct_appointments.sql"
    lines = model.read_text().splitlines()
    model.write_text("\n".join(x for x in lines if not x.startswith(("{%", "where"))))
    assert check(task, tmp_path / "work").data_correct


@pytest.mark.parametrize("task", TASKS, ids=name)
def test_generator_reproduces_the_committed_files(task, tmp_path):
    subprocess.run([sys.executable, task.path / "hidden" / "generate.py", tmp_path], check=True)
    made = [p for p in tmp_path.rglob("*") if p.is_file()]
    assert made
    for path in made:
        assert path.read_bytes() == (task.path / path.relative_to(tmp_path)).read_bytes()


@pytest.mark.parametrize("task", TASKS, ids=name)
def test_agent_never_sees_the_answers(task, tmp_path):
    prepare(task, tmp_path / "work")
    names = {p.name for p in (tmp_path / "work").rglob("*")}
    assert "TICKET.md" in names
    assert not names & {"hidden", "solutions", "expected.csv", "generate.py", "task.yaml"}


def test_prepare_refuses_a_folder_with_files(tmp_path):
    (tmp_path / "mine.txt").write_text("keep me")
    with pytest.raises(ValueError, match="not empty"):
        prepare(TASKS[0], tmp_path)
