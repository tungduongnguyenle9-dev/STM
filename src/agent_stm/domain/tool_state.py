"""Domain model for an individual tool call."""

from typing import Self

from pydantic import Field, model_validator

from .base import DomainModel
from .enums import ToolStatus
from .types import Identifier, UtcDatetime


class ToolState(DomainModel):
    """Bounded short-term memory data describing one tool call."""

    tool_call_id: Identifier
    tool_name: Identifier
    status: ToolStatus

    input_summary: str | None = Field(
        default=None,
        min_length=1,
        max_length=1000,
        description=(
            "Short reasoning-level description of why the tool was called "
            "and what input/query was used. This is not the raw tool input."
        ),
    )

    output_summary: str | None = Field(
        default=None,
        min_length=1,
        max_length=2000,
        description=(
            "Distilled result useful for agent reasoning. "
            "This is never the raw tool output payload."
        ),
    )

    error_message: str | None = Field(
        default=None,
        min_length=1,
        max_length=1000,
    )

    called_at: UtcDatetime
    completed_at: UtcDatetime | None = None
    retry_count: int = Field(default=0, ge=0, le=20)

    related_task_id: Identifier | None = None
    related_step: str | None = Field(default=None, min_length=1, max_length=200)

    execution_group_id: Identifier | None = None
    depends_on: list[Identifier] = Field(default_factory=list, max_length=10)

    result_consumed: bool = False

    @model_validator(mode="after")
    def validate_execution_state(self) -> Self:
        if len(self.depends_on) != len(set(self.depends_on)):
            raise ValueError("depends_on must contain unique tool call identifiers")
        if self.tool_call_id in self.depends_on:
            raise ValueError("tool call must not depend on itself")

        if self.status == ToolStatus.PENDING:
            if self.completed_at is not None:
                raise ValueError("pending tool call must not include completed_at")
            if self.error_message is not None:
                raise ValueError("pending tool call must not include error_message")
            if self.result_consumed:
                raise ValueError("pending tool call result cannot be consumed")
            return self

        if self.completed_at is None:
            raise ValueError("completed tool call must include completed_at")
        if self.completed_at < self.called_at:
            raise ValueError("completed_at must not be before called_at")

        if self.status == ToolStatus.SUCCESS and self.error_message is not None:
            raise ValueError("successful tool call must not include error_message")
        if self.status == ToolStatus.FAILED and self.error_message is None:
            raise ValueError("failed tool call must include error_message")
        return self
