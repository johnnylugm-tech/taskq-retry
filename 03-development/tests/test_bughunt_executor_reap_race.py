"""Bug-hunt repro: the kill path must not derive the process group from a reaped leader.

Finding service/executor#3 (T-13 / T-12 PID-reap race): ``_kill_process_group`` resolved the
group to signal with ``os.getpgid(proc.pid)`` at kill time. Under asyncio's default
ThreadedChildWatcher the direct child is reaped the instant it exits, so if the direct child
exits early while a forked grandchild keeps the stdout/stderr pipe open, ``_collect_output``
never sees EOF, the per-run timeout fires, and ``os.getpgid(proc.pid)`` raises
ProcessLookupError on the already-reaped leader. That was swallowed and ``os.killpg`` never ran,
orphaning the grandchild (and risking SIGKILL of a reused PID). These tests fork a grandchild
that holds the pipe open behind a direct child that exits early, and assert the grandchild is
killed on both the timeout and the cancellation paths.
"""
import asyncio
import os
import time
import uuid

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from taskq_api.models.base import Base
from taskq_api.models.task import Task
from taskq_api.models.task_result import TaskResult
from taskq_api.service import executor


@pytest.fixture
def engine(tmp_path, monkeypatch):
    url = f"sqlite:///{tmp_path / 'taskq.db'}"
    monkeypatch.setenv("TASKQ_DB_URL", url)
    eng = create_engine(url)
    Base.metadata.create_all(eng)
    yield eng
    eng.dispose()


def _seed(engine, command):
    run_id = str(uuid.uuid4())
    with Session(engine) as s:
        task = Task(command=command, name=f"t-{run_id}")
        s.add(task)
        s.flush()
        s.add(TaskResult(id=run_id, task_id=task.id, status="pending"))
        s.commit()
    return run_id


def _status(engine, run_id):
    with Session(engine) as s:
        return s.get(TaskResult, run_id).status


def _alive(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True


def _wait_dead(pid, timeout=2.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if not _alive(pid):
            return True
        time.sleep(0.05)
    return False


def _early_exit_forking_command(pidfile):
    """A direct child that backgrounds a grandchild and then exits immediately.

    The grandchild (``sleep 30``) inherits and holds the executor's stdout/stderr pipe open, so
    _collect_output hangs to EOF and the run times out. The direct child (``sh``) exits right
    after recording the grandchild's PID, so the default ThreadedChildWatcher reaps it before the
    kill path runs — the exact state that made os.getpgid(proc.pid) raise on the reaped leader.
    """
    return f"sh -c 'sleep 30 & echo $! > {pidfile}'"


def _read_grandchild_pid(pidfile, timeout=2.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if pidfile.exists():
            text = pidfile.read_text().strip()
            if text:
                return int(text)
        time.sleep(0.02)
    raise AssertionError("grandchild never recorded its PID")


def test_bughunt_timeout_reaps_grandchild_after_leader_reaped(engine, tmp_path):
    """service/executor#3: timeout kill must reap the grandchild even once the leader is reaped."""
    pidfile = tmp_path / "grandchild.pid"
    command = _early_exit_forking_command(pidfile)
    run_id = _seed(engine, command)

    async def scenario():
        ex = executor.Executor(engine, max_concurrent=2, drain_timeout=5.0, task_timeout=1.0)
        await ex.start()
        await ex.run(run_id, command)
        await ex.drain()

    asyncio.run(scenario())

    assert _status(engine, run_id) == "timeout"
    grandchild_pid = _read_grandchild_pid(pidfile)
    try:
        assert _wait_dead(grandchild_pid), "grandchild orphaned after timeout kill (reaped-leader race)"
    finally:
        try:
            os.kill(grandchild_pid, 9)
        except ProcessLookupError:
            pass


def test_bughunt_cancel_reaps_grandchild_after_leader_reaped(engine, tmp_path):
    """service/executor#3: cancellation kill must reap the grandchild even once the leader is reaped."""
    pidfile = tmp_path / "grandchild.pid"
    command = _early_exit_forking_command(pidfile)
    run_id = _seed(engine, command)

    async def scenario():
        ex = executor.Executor(engine, max_concurrent=2, drain_timeout=0.5, task_timeout=30.0)
        await ex.start()
        ex.submit(run_id, command)
        for _ in range(100):
            await asyncio.sleep(0.02)
            if pidfile.exists():
                break
        await ex.drain()

    asyncio.run(scenario())

    assert _status(engine, run_id) == "interrupted"
    grandchild_pid = _read_grandchild_pid(pidfile)
    try:
        assert _wait_dead(grandchild_pid), "grandchild orphaned after cancel kill (reaped-leader race)"
    finally:
        try:
            os.kill(grandchild_pid, 9)
        except ProcessLookupError:
            pass
