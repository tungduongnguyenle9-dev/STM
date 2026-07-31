"""Domain model for a temporary constraint."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from .enums import ConstraintScope, ConstraintStatus
from .types import Priority


class Constraint(BaseModel):
    """A temporary rule applying to a session, task, or step."""

    constraint_id: str

    text: str = Field(max_length=1000)

    source: Literal["user", "tool"]

    priority: Priority = "high"

    scope: ConstraintScope = ConstraintScope.SESSION
    status: ConstraintStatus = ConstraintStatus.ACTIVE

    source_message_id: str | None = None
    source_tool_call_id: str | None = None
    source_question_id: str | None = None

    related_task_id: str | None = None
    related_step: str | None = None

    created_at: datetime
    updated_at: datetime | None = None
    expires_at: datetime | None = None

    supersedes_constraint_id: str | None = None
