"""Bug-hunt repro: v3 downgrade must not lose task_results for tasks with >1 run.

Findings: migrations/versions/v3_split_results.py#1, v3_split_results#1, v3_split_results.py#2.
SPEC.md:130-143 require the v3 down/up round-trip to preserve every column value
(資料不得遺失 / 樣本資料的欄位值必須逐欄相同). A task owns one task_results row per run
(results.add on every POST /run), so the single-valued tasks.result_json column must hold
all of them, not only the last.
"""
import sqlite3
from pathlib import Path

from alembic import command
from alembic.config import Config

_SRC = Path(__file__).resolve().parent.parent / "src"
_MIGRATIONS = _SRC / "migrations"


def _cfg(db_file: Path) -> Config:
    cfg = Config()
    cfg.set_main_option("script_location", str(_MIGRATIONS))
    cfg.set_main_option("sqlalchemy.url", f"sqlite:///{db_file}")
    return cfg


def _dump(db_file: Path, table: str, order_by: str):
    con = sqlite3.connect(db_file)
    try:
        return con.execute(f"SELECT * FROM {table} ORDER BY {order_by}").fetchall()
    finally:
        con.close()


def _insert_task_head(con, idx: int) -> str:
    task_id = f"00000000-0000-4000-8000-{idx:012d}"
    con.execute(
        "INSERT INTO tasks (id, command, name, status, created_at) "
        "VALUES (?, 'echo hello', ?, 'pending', '2026-01-01 00:00:00')",
        (task_id, f"task-{idx}"),
    )
    return task_id


def _insert_result(con, rid: str, task_id: str, stdout_tail: str, duration_ms: int, finished_at: str) -> None:
    con.execute(
        "INSERT INTO task_results (id, task_id, status, exit_code, stdout_tail, stderr_tail, duration_ms, finished_at) "
        "VALUES (?, ?, 'done', 0, ?, '', ?, ?)",
        (rid, task_id, stdout_tail, duration_ms, finished_at),
    )


def test_bughunt_v3_downgrade_preserves_every_run_of_a_multi_run_task(tmp_path):
    db_file = tmp_path / "multi.db"
    cfg = _cfg(db_file)
    command.upgrade(cfg, "head")

    con = sqlite3.connect(db_file)
    task_id = _insert_task_head(con, 0)
    # three runs of the SAME task -> three task_results rows
    # finished_at carries microseconds, exactly as the executor writes it (_utcnow()).
    _insert_result(con, "10000000-0000-4000-8000-000000000001", task_id, "first", 11, "2026-01-01 00:00:01.000000")
    _insert_result(con, "10000000-0000-4000-8000-000000000002", task_id, "second", 22, "2026-01-01 00:00:02.000000")
    _insert_result(con, "10000000-0000-4000-8000-000000000003", task_id, "third", 33, "2026-01-01 00:00:03.000000")
    con.commit()
    con.close()

    results_before = _dump(db_file, "task_results", "id")
    assert len(results_before) == 3

    command.downgrade(cfg, "-1")  # v3 -> v2: results collapse into tasks.result_json
    command.upgrade(cfg, "head")  # v2 -> v3: rebuild task_results

    results_after = _dump(db_file, "task_results", "id")
    assert len(results_after) == 3  # no run silently dropped
    assert results_after == results_before  # every column preserved
