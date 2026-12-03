"""Pydantic request/response models.

[FR-01] Citations: SPEC.md:82, SPEC.md:88, SPEC.md:90-91.
"""
# pragma: no error-handling -- declarations only (no I/O of their own)
from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from taskq_api.service.validation import MAX_COMMAND_LEN, MAX_NAME_LEN, validate_command

TaskStatus = Literal["pending", "running", "succeeded", "failed"]


class TaskCreate(BaseModel):
    """POST /v1/tasks body. [FR-01]"""

    name: str = Field(min_length=1, max_length=MAX_NAME_LEN)
    command: str = Field(min_length=1, max_length=MAX_COMMAND_LEN)

    _check_command = field_validator("command")(validate_command)


class TaskOut(BaseModel):
    """Full task representation. [FR-01]"""

    model_config = ConfigDict(from_attributes=True)

    id: str
    command: str
    name: str
    status: str
    created_at: datetime


class TaskPage(BaseModel):
    """Cursor-paginated task list. [FR-01]"""

    items: list[TaskOut]
    next_cursor: Optional[str] = None
