"""Bug-hunt repro: timeout/cancel kill must reap grandchildren, not only the direct child.

Findings service/executor.execute#1 and service/executor#3 (T-12 orphan-process DoS):
``execute`` spawns the task with no new session/process group, so on the timeout and
cancellation paths ``proc.kill()`` signals only the direct child's PID. A process the task
itself forks is reparented to init and survives as an orphan, defeating the T-12 "no orphan"
guarantee and the T-13 concurrency cap. These tests fork a real grandchild and assert it is
dead after the executor reaps the hung task.
"""
import asyncio
import os
import shlex
import sys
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
    """A reaped grandchild may be a zombie for a moment before init collects it; poll briefly."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if not _alive(pid):
            return True
        time.sleep(0.05)
    return False


def _forking_command(pidfile):
    """A task that forks a long-lived grandchild, records its PID, then hangs past the timeout.

    The grandchild detaches its std streams (DEVNULL) so it does NOT hold the executor's
    stdout/stderr pipe write-ends open; that keeps the *direct child* reap clean and lets the
    test assert specifically on the orphaned grandchild rather than on a stuck pipe.
    """
    prog = (
        "import subprocess, time\n"
        "p = subprocess.Popen(['sleep', '30'], stdin=subprocess.DEVNULL, "
        "stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)\n"
        f"open({str(pidfile)!r}, 'w').write(str(p.pid))\n"
        "time.sleep(30)\n"
    )
    return f"{shlex.quote(sys.executable)} -c {shlex.quote(prog)}"


def test_bughunt_timeout_reaps_grandchild(engine, tmp_path):
    """service/executor.execute#1 / service/executor#3: timeout path must kill grandchildren."""
    pidfile = tmp_path / "grandchild.pid"
    command = _forking_command(pidfile)
    run_id = _seed(engine, command)

    async def scenario():
        ex = executor.Executor(engine, max_concurrent=2, drain_timeout=5.0, task_timeout=1.0)
        await ex.start()
        await ex.run(run_id, command)
        await ex.drain()

    asyncio.run(scenario())

    assert _status(engine, run_id) == "timeout"
    assert pidfile.exists(), "grandchild never recorded its PID before the parent was killed"
    grandchild_pid = int(pidfile.read_text())
    try:
        assert _wait_dead(grandchild_pid), "grandchild orphaned after timeout kill (T-12 DoS)"
    finally:
        try:
            os.kill(grandchild_pid, 9)
        except ProcessLookupError:
            pass


def test_bughunt_cancel_reaps_grandchild(engine, tmp_path):
    """service/executor.execute#1: drain/cancellation path must also kill grandchildren."""
    pidfile = tmp_path / "grandchild.pid"
    command = _forking_command(pidfile)
    run_id = _seed(engine, command)

    async def scenario():
        ex = executor.Executor(engine, max_concurrent=2, drain_timeout=0.5, task_timeout=30.0)
        await ex.start()
        ex.submit(run_id, command)
        # let the grandchild spawn and record its PID before drain cancels the job
        for _ in range(40):
            await asyncio.sleep(0.05)
            if pidfile.exists():
                break
        await ex.drain()

    asyncio.run(scenario())

    assert _status(engine, run_id) == "interrupted"
    assert pidfile.exists(), "grandchild never recorded its PID before cancellation"
    grandchild_pid = int(pidfile.read_text())
    try:
        assert _wait_dead(grandchild_pid), "grandchild orphaned after cancel kill (T-12 DoS)"
    finally:
        try:
            os.kill(grandchild_pid, 9)
        except ProcessLookupError:
            pass


def test_bughunt_kill_group_tolerates_already_exited_child():
    """service/executor#3: killing the group of a child that already exited must not raise."""

    async def scenario():
        proc = await asyncio.create_subprocess_exec(sys.executable, "-c", "pass", start_new_session=True)
        await proc.wait()
        executor._kill_process_group(proc)
        return proc.returncode

    assert asyncio.run(scenario()) == 0


def test_bughunt_kill_group_never_signals_own_process_group():
    """service/executor#3: a child sharing our process group must be killed alone, never the group.

    If the child is not a group leader (e.g. start_new_session is lost), os.getpgid(child) is the
    caller's own group; SIGKILLing it would take down the server (and its test runner) with it.
    """

    async def scenario():
        proc = await asyncio.create_subprocess_exec(sys.executable, "-c", "import time; time.sleep(30)")
        assert os.getpgid(proc.pid) == os.getpgrp()
        executor._kill_process_group(proc)
        return await asyncio.wait_for(proc.wait(), 5.0)

    assert asyncio.run(scenario()) == -9
