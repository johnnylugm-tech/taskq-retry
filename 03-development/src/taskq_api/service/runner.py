"""Run state machine.

[FR-02] Citations: SPEC.md:97.
"""
# pragma: no error-handling -- pure functions/definitions with no I/O; failures are raised to the caller
from taskq_api.models.task_result import INITIAL_STATUS

__all__ = ["INITIAL_STATUS", "is_transition_allowed"]

# Terminal states (done, failed, timeout, interrupted) have no entry: nothing leaves them.
# A run cancelled while still queued on the concurrency semaphore is drained straight from
# pending to interrupted (it never reached running), so that edge is legal too.
_TRANSITIONS = {
    "pending": {"running", "interrupted"},
    "running": {"done", "failed", "timeout", "interrupted"},
}


def is_transition_allowed(from_status: str, to_status: str) -> bool:
    """Return True if `from_status -> to_status` is a legal run transition. [FR-02]"""
    return to_status in _TRANSITIONS.get(from_status, set())
