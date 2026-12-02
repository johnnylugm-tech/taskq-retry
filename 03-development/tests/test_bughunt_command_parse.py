"""Bug-hunt repro: a run must reach a terminal state even if the command cannot be spawned.

Finding: service/executor#1. Command validation (validation.py) only rejects NUL/CR/LF and
min_length 1, so a whitespace-only command (shlex.split -> []) and a lone-quote command
(shlex.split -> ValueError) both pass. execute() only catches OSError, so:
  - "   " -> create_subprocess_exec() with no program -> TypeError
  - '"'   -> shlex.split raises ValueError
Neither is caught; the exception escapes after the run was already set to 'running', leaving it
stranded in 'running' with no terminal state. The fix must mark such runs 'failed'.
"""
import asyncio
import uuid

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from taskq_api.models.base import Base
from taskq_api.models.task import Task
from taskq_api.models.task_result import TaskResult
from taskq_api.service import executor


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


@pytest.fixture
def engine(tmp_path):
    url = f"sqlite:///{tmp_path / 'cmd.db'}"
    eng = create_engine(url)
    Base.metadata.create_all(eng)
    yield eng
    eng.dispose()


@pytest.mark.parametrize("command", ["   ", '"'])
def test_bughunt_unspawnable_command_marks_failed_not_stranded(engine, command):
    run_id = _seed(engine, command)
    asyncio.run(executor.execute(engine, run_id, command, timeout=5.0))
    assert _status(engine, run_id) == "failed"
