"""Subprocess execution of a run.

[FR-02] Citations: SPEC.md:96-98.
[FR-08] Asynchronous executor: TaskGroup drain, concurrency cap, timeout kill, cancellation.
Citations: SPEC.md:145-150, SPEC.md:381.
"""
import asyncio
import logging
import os
import shlex
import signal
import time
from datetime import datetime, timezone
from typing import Any, Optional, cast

from taskq_api.repository.session import DbEngine
from taskq_api.repository.unit_of_work import UnitOfWork
from taskq_api.service import runner
from taskq_api.service.redaction import redact

TAIL_BYTES = 4096
_log = logging.getLogger(__name__)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _tail(data: bytes) -> str:
    text = data[-TAIL_BYTES:].decode(errors="replace")
    return redact(text)


async def _read_tail_stream(stream: asyncio.StreamReader) -> bytes:
    """Drain a pipe to EOF, keeping only the last TAIL_BYTES resident. [T-13]

    communicate() would hold the child's whole output in memory before truncation; reading in
    chunks and discarding all but the tail bounds the executor's memory regardless of how much
    the child writes, while still consuming the pipe so the child is not blocked.
    """
    buf = bytearray()
    while True:
        chunk = await stream.read(65536)
        if not chunk:
            break
        buf += chunk
        if len(buf) > TAIL_BYTES:
            del buf[:-TAIL_BYTES]
    return bytes(buf)


async def _collect_output(proc: "asyncio.subprocess.Process") -> tuple[bytes, bytes]:
    """Read both pipes with bounded memory, then reap the process. [T-13]"""
    # the process is always spawned with stdout=PIPE and stderr=PIPE, so both readers exist
    stdout = cast(asyncio.StreamReader, proc.stdout)
    stderr = cast(asyncio.StreamReader, proc.stderr)
    out, err = await asyncio.gather(_read_tail_stream(stdout), _read_tail_stream(stderr))
    await proc.wait()
    return out, err


def _kill_process_group(proc: "asyncio.subprocess.Process", pgid: Optional[int] = None) -> None:
    """SIGKILL the task's whole process group so forked grandchildren are reaped too. [T-12]

    The task is spawned with start_new_session=True, making its direct child the leader of a new
    process group; signalling that group (not just proc.pid) terminates any process the task
    forked, preventing orphans that would survive and defeat the T-13 concurrency cap.
    A child that shares our own group is killed alone: signalling that group would kill us too.

    `pgid` is the group id captured synchronously at spawn (== the leader's pid). It must be
    passed for the real task path: the default ThreadedChildWatcher reaps the direct child the
    instant it exits, so deriving the group from os.getpgid(proc.pid) at kill time races with
    that reap and raises ProcessLookupError even while a forked grandchild still holds the group
    open, orphaning it. The captured pgid stays valid for killpg while any group member lives.
    """
    try:
        if pgid is None:
            pgid = os.getpgid(proc.pid)
        if pgid == os.getpgrp():
            proc.kill()
        else:
            os.killpg(pgid, signal.SIGKILL)
    except ProcessLookupError:
        pass  # every member of the group already exited; nothing left to signal


def _set_status(engine: DbEngine, run_id: str, status: str, **fields: Any) -> None:
    with UnitOfWork(engine) as uow:
        row = uow.get_run(run_id)
        if row is None:
            raise RuntimeError(f"run {run_id} not found")
        if not runner.is_transition_allowed(row.status, status):
            raise RuntimeError(f"illegal run transition {row.status} -> {status}")
        row.status = status
        for k, v in fields.items():
            setattr(row, k, v)


async def execute(engine: DbEngine, run_id: str, command: str, timeout: Optional[float] = None) -> None:
    """Run `command` without a shell, enforcing the timeout (default TASKQ_TASK_TIMEOUT), and persist the outcome. [FR-02]"""
    _set_status(engine, run_id, "running")
    if timeout is None:
        timeout = float(os.environ["TASKQ_TASK_TIMEOUT"])
    start = time.monotonic()
    out = err = b""
    exit_code = None
    try:
        argv = shlex.split(command)  # may raise ValueError on an unbalanced quote
        if not argv:
            raise ValueError("command is empty after parsing")
        proc = await asyncio.create_subprocess_exec(
            *argv,
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
            start_new_session=True)  # own process group so kill reaps forked grandchildren [T-12]
        pgid = proc.pid  # group leader id, captured now; valid for killpg even after the leader is reaped [T-12]
    except (OSError, ValueError) as exc:
        status, err = "failed", str(exc).encode()
    else:
        try:
            out, err = await asyncio.wait_for(_collect_output(proc), timeout)
            exit_code = proc.returncode
            status = "done" if exit_code == 0 else "failed"
        except asyncio.TimeoutError:
            _kill_process_group(proc, pgid)
            await proc.wait()
            status = "timeout"
        except asyncio.CancelledError:
            _kill_process_group(proc, pgid)
            await proc.wait()
            raise
    _set_status(
        engine, run_id, status, exit_code=exit_code, stdout_tail=_tail(out), stderr_tail=_tail(err),
        duration_ms=int((time.monotonic() - start) * 1000),
        finished_at=_utcnow())


class Executor:
    """Bounded background executor with graceful drain. [FR-08]

    Citations: SPEC.md:146-150, SPEC.md:381.
    """

    def __init__(self, engine: DbEngine, max_concurrent: int, drain_timeout: float, task_timeout: float) -> None:
        self._engine = engine
        self._drain_timeout = drain_timeout
        self._task_timeout = task_timeout
        self._sem = asyncio.Semaphore(max_concurrent)
        self._group: Optional[asyncio.TaskGroup] = None
        self._jobs: set[asyncio.Task[None]] = set()
        self.running = 0
        self.peak_running = 0

    async def start(self) -> None:
        """Open the TaskGroup that owns every submitted job. [FR-02]"""
        self._group = asyncio.TaskGroup()
        await self._group.__aenter__()

    def submit(self, run_id: str, command: str, timeout: Optional[float] = None) -> None:
        """Enqueue a run without blocking; it waits for a free concurrency slot. [FR-02]

        `timeout` overrides the executor's default per-run timeout for this run (the request
        path passes the current TASKQ_TASK_TIMEOUT); None keeps the executor default.
        """
        assert self._group is not None, "Executor.start() must be called before submit()"
        job = self._group.create_task(self._job(run_id, command, timeout))
        self._jobs.add(job)
        job.add_done_callback(self._jobs.discard)

    async def _job(self, run_id: str, command: str, timeout: Optional[float] = None) -> None:
        try:
            await self.run(run_id, command, timeout)
        except asyncio.CancelledError:
            _set_status(self._engine, run_id, "interrupted", finished_at=_utcnow())
            raise
        except Exception:  # a failed run must not abort sibling jobs in the TaskGroup
            _log.exception("run %s failed", run_id)

    async def run(self, run_id: str, command: str, timeout: Optional[float] = None) -> None:
        """Execute under the concurrency cap and wait for completion. [FR-02]"""
        async with self._sem:
            self.running += 1
            self.peak_running = max(self.peak_running, self.running)
            try:
                await execute(self._engine, run_id, command, self._task_timeout if timeout is None else timeout)
            finally:
                self.running -= 1

    async def drain(self) -> None:
        """Wait up to drain_timeout for in-flight jobs; cancel (-> interrupted) the rest. [FR-02]"""
        if self._group is None:
            return
        if self._jobs:
            _, pending = await asyncio.wait(set(self._jobs), timeout=self._drain_timeout)
            for job in pending:
                job.cancel()
        group, self._group = self._group, None
        await group.__aexit__(None, None, None)
