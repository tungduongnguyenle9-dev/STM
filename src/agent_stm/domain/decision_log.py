"""Domain model for an important session decision."""

from datetime import datetime

from pydantic import BaseModel, Field


class DecisionLogItem(BaseModel):
    """An important decision made within the current session or task."""

    decision_id: str

    decision: str = Field(max_length=1000)
    reason: str | None = Field(default=None, max_length=1000)

    source_message_id: str | None = None
    source_tool_call_id: str | None = None
    source_question_id: str | None = None

    related_task_id: str | None = None

    created_at: datetime
