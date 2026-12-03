"""RFC 7807 problem+json errors.

[FR-10] Citations: SPEC.md:88-89, SPEC.md:164-168.
"""
# pragma: no error-handling -- pure functions/definitions with no I/O; failures are raised to the caller
import logging
import uuid

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

PROBLEM_JSON = "application/problem+json"
logger = logging.getLogger("taskq_api.errors")


class ApiError(Exception):
    """Error carrying an HTTP status and problem type. [FR-10]"""

    def __init__(self, status: int, type_: str, title: str, detail: str = "",
                 headers: dict[str, str] | None = None):
        super().__init__(title)
        self.headers = headers
        self.status = status
        self.type = type_
        self.title = title
        self.detail = detail


def _problem(request: Request, status: int, type_: str, title: str, detail: str,
             headers: dict[str, str] | None = None) -> JSONResponse:
    """Build a problem+json response and log it under a fresh correlation id. [FR-10]"""
    correlation_id = str(uuid.uuid4())
    logger.warning("problem %s status=%s path=%s correlation_id=%s", type_, status, request.url.path, correlation_id)
    return JSONResponse(
        status_code=status,
        headers={**(headers or {}), "X-Correlation-Id": correlation_id},
        media_type=PROBLEM_JSON,
        content={
            "type": type_,
            "title": title,
            "status": status,
            "detail": detail,
            "instance": request.url.path,
            "correlation_id": correlation_id,
        },
    )


def internal_error(request: Request) -> JSONResponse:
    """500 problem+json with a fixed, non-leaking detail. [FR-10]"""
    return _problem(request, 500, "/errors/internal", "Internal Server Error", "internal server error")


def service_unavailable(request: Request) -> JSONResponse:
    """503 problem+json when the database cannot be reached. [FR-06]"""
    return _problem(request, 503, "/errors/not-ready", "Service Unavailable", "database unavailable")


def install_handlers(app: FastAPI) -> None:
    """Register problem+json handlers on the app. [FR-10]"""

    @app.exception_handler(ApiError)
    async def _api_error(request: Request, exc: ApiError) -> JSONResponse:
        return _problem(request, exc.status, exc.type, exc.title, exc.detail, exc.headers)

    @app.exception_handler(RequestValidationError)
    async def _validation(request: Request, exc: RequestValidationError) -> JSONResponse:
        detail = "; ".join(f"{'.'.join(str(p) for p in e['loc'])}: {e['msg']}" for e in exc.errors())
        return _problem(request, 422, "/errors/validation", "Validation error", detail)
