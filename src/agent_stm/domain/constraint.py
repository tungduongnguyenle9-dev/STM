"""Domain model for a temporary constraint."""

from typing import Literal, Self

from pydantic import Field, model_validator

from .base import DomainModel
from .enums import ConstraintScope, ConstraintStatus
from .types import Identifier, Priority, UtcDatetime


class Constraint(DomainModel):
    """A temporary rule applying to a session, task, or step."""

    constraint_id: Identifier

    text: str = Field(min_length=1, max_length=1000)

    source: Literal["user", "tool"]

    priority: Priority = "high"

    scope: ConstraintScope = ConstraintScope.SESSION
    status: ConstraintStatus = ConstraintStatus.ACTIVE

    source_message_id: Identifier | None = None
    source_tool_call_id: Identifier | None = None
    source_question_id: Identifier | None = None

    related_task_id: Identifier | None = None
    related_step: str | None = Field(default=None, min_length=1, max_length=200)

    created_at: UtcDatetime
    updated_at: UtcDatetime | None = None
    expires_at: UtcDatetime | None = None

    supersedes_constraint_id: Identifier | None = None

    @model_validator(mode="after")
    def validate_timestamps(self) -> Self:
        for field_name, value in (
            ("updated_at", self.updated_at),
            ("expires_at", self.expires_at),
        ):
            if value is not None and value < self.created_at:
                raise ValueError(f"{field_name} must not be before created_at")
        return self
