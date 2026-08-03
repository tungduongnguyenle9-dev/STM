"""Domain model for a related group of tool calls."""

from typing import Self

from pydantic import Field, model_validator

from .base import DomainModel
from .enums import ToolExecutionGroupStatus
from .types import Identifier, UtcDatetime


class ToolExecutionGroup(DomainModel):
    """State of a group of related or parallel tool calls."""

    execution_group_id: Identifier
    related_task_id: Identifier | None = None
    related_step: str | None = Field(default=None, min_length=1, max_length=200)

    tool_call_ids: list[Identifier] = Field(min_length=1, max_length=10)

    status: ToolExecutionGroupStatus = ToolExecutionGroupStatus.PENDING

    started_at: UtcDatetime
    completed_at: UtcDatetime | None = None

    @model_validator(mode="after")
    def validate_execution_state(self) -> Self:
        if len(self.tool_call_ids) != len(set(self.tool_call_ids)):
            raise ValueError("tool_call_ids must contain unique identifiers")

        terminal_statuses = {
            ToolExecutionGroupStatus.PARTIAL_SUCCESS,
            ToolExecutionGroupStatus.SUCCESS,
            ToolExecutionGroupStatus.FAILED,
        }
        if self.status in terminal_statuses and self.completed_at is None:
            raise ValueError("terminal execution group must include completed_at")
        if self.status not in terminal_statuses and self.completed_at is not None:
            raise ValueError(
                "pending or running execution group must not include completed_at"
            )
        if self.completed_at is not None and self.completed_at < self.started_at:
            raise ValueError("completed_at must not be before started_at")
        return self
