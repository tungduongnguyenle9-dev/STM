"""Domain model for an individual tool call."""

from datetime import datetime

from pydantic import BaseModel, Field

from .enums import ToolStatus


class ToolState(BaseModel):
    """Bounded short-term memory data describing one tool call."""

    tool_call_id: str
    tool_name: str
    status: ToolStatus

    input_summary: str | None = Field(
        default=None,
        max_length=1000,
        description=(
            "Short reasoning-level description of why the tool was called "
            "and what input/query was used. This is not the raw tool input."
        ),
    )

    output_summary: str | None = Field(
        default=None,
        max_length=2000,
        description=(
            "Distilled result useful for agent reasoning. "
            "This is never the raw tool output payload."
        ),
    )

    error_message: str | None = Field(default=None, max_length=1000)

    called_at: datetime
    completed_at: datetime | None = None
    retry_count: int = Field(default=0, ge=0)

    related_task_id: str | None = None
    related_step: str | None = None

    execution_group_id: str | None = None
    depends_on: list[str] = Field(default_factory=list, max_length=10)

    result_consumed: bool = False
