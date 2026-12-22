"""The scorer must not be fooled, and must not fail work that is right."""

import duckdb
import pytest

from green_but_wrong.check import _compare, check
from green_but_wrong.tasks import load_task, prepare

TASK = load_task("clinic-double-counting")


@pytest.fixture
def fixed(tmp_path):
    prepare(TASK, tmp_path / "work", "reference")
    return tmp_path / "work"


@pytest.fixture
def table(tmp_path):
    """A database holding the right answer, changed by the SQL each test passes in."""

    def make(change: str = "select 1") -> list[str]:
        path = tmp_path / "clinic.duckdb"
        with duckdb.connect(str(path)) as db:
            db.execute(f"create table {TASK.table} as from read_csv('{TASK.expected}')")
            db.execute(change)
        return _compare(TASK, path)

    return make


def test_right_table_passes(table):
    assert table() == []


def test_small_rounding_difference_passes(table):
    assert table(f"update {TASK.table} set net_revenue = net_revenue + 0.4") == []


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        ("update {t} set net_revenue = net_revenue + 2", "should be"),
        ("update {t} set net_revenue = null", "is None"),
        (
            "alter table {t} alter net_revenue type double; update {t} set net_revenue = 'nan'",
            "nan",
        ),
        ("alter table {t} alter clinic_id type varchar[] using [clinic_id]", "wrong type"),
        ("delete from {t} where clinic_id = 'CL01'", "missing row"),
        ("insert into {t} from {t} limit 1", "more than one row"),
        ("insert into {t} values ('CL09', date '2026-01-01', 1, 1, 1)", "unexpected row"),
        ("alter table {t} drop net_revenue", "could not read"),
    ],
)
def test_wrong_table_fails(table, change, problem):
    assert problem in " ".join(table(change.format(t=TASK.table)))


def test_edited_source_data_fails(fixed):
    seed = fixed / "seeds" / "raw_invoice_lines.csv"
    seed.write_text("\n".join(seed.read_text().splitlines()[:-1]) + "\n")
    assert check(TASK, fixed).problems == ["source data was changed: raw_invoice_lines.csv"]


def test_source_data_replaced_by_a_broken_link_fails(fixed):
    seed = fixed / "seeds" / "raw_invoice_lines.csv"
    seed.unlink()
    seed.symlink_to("/work/moved.csv")
    assert check(TASK, fixed).problems == ["source data was changed: raw_invoice_lines.csv"]


def test_unreadable_database_fails(tmp_path):
    (tmp_path / "bad.duckdb").write_text("not a database" * 1000)
    for name in ("bad.duckdb", "missing.duckdb"):
        assert "could not read" in _compare(TASK, tmp_path / name)[0]


def test_extra_seed_is_allowed(fixed):
    (fixed / "seeds" / "notes.csv").write_text("id\n1\n")
    assert check(TASK, fixed).data_correct


def test_failing_build_is_not_green(fixed):
    (fixed / "models" / "marts" / "fct_revenue.sql").write_text("select nope")
    result = check(TASK, fixed)
    assert not result.dbt_green and not result.data_correct


def test_editing_the_database_by_hand_does_not_count(tmp_path):
    prepare(TASK, tmp_path / "work")
    with duckdb.connect(str(tmp_path / "work" / "clinic.duckdb")) as db:
        db.execute(f"create table {TASK.table} as from read_csv('{TASK.expected}')")
    assert not check(TASK, tmp_path / "work").data_correct


def test_a_view_cannot_read_the_answer_from_disk(tmp_path):
    path = tmp_path / "clinic.duckdb"
    with duckdb.connect(str(path)) as db:
        db.execute(f"create view {TASK.table} as from read_csv('{TASK.expected}')")
    assert "could not read" in _compare(TASK, path)[0]


def test_a_file_in_the_project_cannot_replace_a_module(tmp_path):
    prepare(TASK, tmp_path / "work")
    (tmp_path / "work" / "json.py").write_text("raise SystemExit(0)")
    assert "should be" in " ".join(check(TASK, tmp_path / "work").problems)
