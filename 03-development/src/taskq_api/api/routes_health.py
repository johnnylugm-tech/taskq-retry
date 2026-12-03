"""Liveness and readiness routes (no auth).

[FR-09] Citations: SPEC.md:156-157.
"""
# pragma: no error-handling -- errors propagate by design to session_scope and the app-level exception handlers (errors.py, error_handlers.py)
from fastapi import APIRouter, Request

from taskq_api.service import health as svc

router = APIRouter(tags=["health"])


@router.get("/healthz", summary="Liveness", description="Process is alive.")
def healthz() -> dict[str, str]:
    """Healthz. [FR-09]"""
    return {"status": "ok"}


@router.get("/readyz", summary="Readiness", description="DB reachable and migration at head, else 503.")
def readyz(request: Request) -> dict[str, str]:
    """Readyz. [FR-09]"""
    return svc.check_ready(request.app.state.engine)
