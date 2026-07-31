"""Domain model for a related group of tool calls."""

from datetime import datetime

from pydantic import BaseModel, Field

from .enums import ToolExecutionGroupStatus


class ToolExecutionGroup(BaseModel):
    """State of a group of related or parallel tool calls."""

    execution_group_id: str
    related_task_id: str | None = None
    related_step: str | None = None

    tool_call_ids: list[str] = Field(default_factory=list, max_length=10)

    status: ToolExecutionGroupStatus = ToolExecutionGroupStatus.PENDING

    started_at: datetime
    completed_at: datetime | None = None
