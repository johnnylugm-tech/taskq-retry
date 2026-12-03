"""Bug-hunt repro: subprocess output must be captured with bounded memory.

Findings: service/executor#2, service/executor#4 (T-13). The module advertises a bounded tail
(TAIL_BYTES) but proc.communicate() first reads the child's entire stdout/stderr into memory;
the tail is applied only afterward. A command that floods stdout (command validation blocks only
NUL/CR/LF) drives the process RSS to the full output size -> memory-exhaustion DoS. The fix must
keep only a bounded tail resident while draining the pipe.
"""
import asyncio
import tracemalloc
import uuid

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from taskq_api.models.base import Base
from taskq_api.models.task import Task
from taskq_api.models.task_result import TaskResult
from taskq_api.service import executor

_OUTPUT_BYTES = 50_000_000  # 50 MB of child output
_PEAK_LIMIT_BYTES = 12_000_000  # bounded capture must stay far under the output size


def _seed(engine, command):
    run_id = str(uuid.uuid4())
    with Session(engine) as s:
        task = Task(command=command, name=f"t-{run_id}")
        s.add(task)
        s.flush()
        s.add(TaskResult(id=run_id, task_id=task.id, status="pending"))
        s.commit()
    return run_id


def _row(engine, run_id):
    with Session(engine) as s:
        r = s.get(TaskResult, run_id)
        return r.status, r.stdout_tail


def test_bughunt_large_output_is_not_fully_buffered(tmp_path):
    url = f"sqlite:///{tmp_path / 'buf.db'}"
    engine = create_engine(url)
    Base.metadata.create_all(engine)
    try:
        command = f"head -c {_OUTPUT_BYTES} /dev/zero"
        run_id = _seed(engine, command)

        tracemalloc.start()
        asyncio.run(executor.execute(engine, run_id, command, timeout=30.0))
        peak = tracemalloc.get_traced_memory()[1]
        tracemalloc.stop()

        status, stdout_tail = _row(engine, run_id)
        assert status == "done"
        assert len(stdout_tail) <= executor.TAIL_BYTES
        # communicate() would hold all 50 MB at once; a bounded reader stays tiny.
        assert peak < _PEAK_LIMIT_BYTES, f"peak traced memory {peak} bytes: full output was buffered"
    finally:
        engine.dispose()


def test_bughunt_read_tail_stream_returns_only_tail_and_stops_at_eof():
    """The reader must keep the last TAIL_BYTES and return at EOF (a spin at EOF would hang the loop)."""
    async def drive():
        reader = asyncio.StreamReader()
        reader.feed_data(b"a" * (executor.TAIL_BYTES + 10))
        reader.feed_data(b"tail-marker")
        reader.feed_eof()
        return await executor._read_tail_stream(reader)

    data = asyncio.run(drive())
    assert len(data) == executor.TAIL_BYTES
    assert data.endswith(b"tail-marker")
