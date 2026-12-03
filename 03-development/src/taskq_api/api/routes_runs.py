"""Task run routes.

[FR-02] Citations: SPEC.md:93-99.
"""
# pragma: no error-handling -- errors propagate by design to session_scope and the app-level exception handlers (errors.py, error_handlers.py)
import uuid
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, ConfigDict, Field

from taskq_api import config
from taskq_api.api.deps import require_scope
from taskq_api.repository.session import DbSession
from taskq_api.repository import results as repo
from taskq_api.service import tasks as svc

router = APIRouter(prefix="/v1/tasks", tags=["runs"])


class RunAccepted(BaseModel):
    """202 body. [FR-02]"""

    run_id: str


class RunOut(BaseModel):
    """One run record. [FR-02]"""

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    run_id: str = Field(validation_alias="id")
    task_id: str
    status: str
    exit_code: Optional[int] = None
    stdout_tail: str = ""
    stderr_tail: str = ""
    duration_ms: Optional[int] = None
    finished_at: Optional[datetime] = None


class RunPage(BaseModel):
    """Run history, newest first. [FR-02]"""

    items: list[RunOut]


@router.post("/{task_id}/run", status_code=202, response_model=RunAccepted, summary="Run task",
             description="Start asynchronous execution (scope write).")
async def run_task(task_id: str, request: Request, session: DbSession = Depends(require_scope("write"))) -> RunAccepted:
    """Run task. [FR-02]"""
    task = svc.get(session, task_id)
    run_id = str(uuid.uuid4())
    repo.add(session, task.id, run_id)
    # Enqueue through the lifespan-owned Executor so the run respects TASKQ_MAX_CONCURRENT and
    # is drained on shutdown. The timeout is read per request so TASKQ_TASK_TIMEOUT (with its
    # safe default) applies without a bare os.environ lookup that could strand the run.
    request.app.state.executor.submit(run_id, task.command, config.task_timeout())
    return RunAccepted(run_id=run_id)


@router.get("/{task_id}/runs", response_model=RunPage, summary="List runs",
            description="Run history, newest first (scope read).")
def list_runs(task_id: str, session: DbSession = Depends(require_scope("read"))) -> RunPage:
    """List runs. [FR-02]"""
    svc.get(session, task_id)
    return RunPage(items=[RunOut.model_validate(r) for r in repo.list_for_task(session, task_id)])
