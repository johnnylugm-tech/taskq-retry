"""Bug-hunt repro: draining must mark a still-queued (pending) run interrupted.

Finding: service/runner.py#1. The async Executor enqueues runs non-blocking and gates
execution behind a semaphore, so an oversubscribed run sits at DB status 'pending' until a
slot frees. drain() cancels such queued jobs; _job then does _set_status(run_id, 'interrupted').
Without a pending -> interrupted edge the state machine rejects that, _set_status raises
RuntimeError inside the CancelledError handler, the TaskGroup aborts and drain() blows up,
stranding the run in 'pending' forever.
"""
import asyncio
import uuid

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from taskq_api.models.base import Base
from taskq_api.models.task import Task
from taskq_api.models.task_result import TaskResult
from taskq_api.service import executor, runner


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


def test_bughunt_runner_allows_pending_to_interrupted():
    assert runner.is_transition_allowed("pending", "interrupted")


def test_bughunt_drain_marks_queued_pending_run_interrupted(tmp_path, monkeypatch):
    url = f"sqlite:///{tmp_path / 'drain.db'}"
    monkeypatch.setenv("TASKQ_DB_URL", url)
    engine = create_engine(url)
    Base.metadata.create_all(engine)
    try:
        held = _seed(engine, "sleep 30")   # occupies the only slot
        queued = _seed(engine, "sleep 30")  # never leaves the semaphore -> stays 'pending'

        async def scenario():
            ex = executor.Executor(engine, max_concurrent=1, drain_timeout=0.3, task_timeout=30.0)
            await ex.start()
            ex.submit(held, "sleep 30")
            ex.submit(queued, "sleep 30")
            await asyncio.sleep(0.3)  # let `held` acquire the slot; `queued` waits
            await ex.drain()          # must not raise

        asyncio.run(scenario())
        assert _status(engine, queued) == "interrupted"
        assert _status(engine, held) == "interrupted"
    finally:
        engine.dispose()
