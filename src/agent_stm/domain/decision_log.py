"""Domain model for an important session decision."""

from pydantic import Field

from .base import DomainModel
from .types import Identifier, UtcDatetime


class DecisionLogItem(DomainModel):
    """An important decision made within the current session or task."""

    decision_id: Identifier

    decision: str = Field(min_length=1, max_length=1000)
    reason: str | None = Field(default=None, min_length=1, max_length=1000)

    source_message_id: Identifier | None = None
    source_tool_call_id: Identifier | None = None
    source_question_id: Identifier | None = None

    related_task_id: Identifier | None = None

    created_at: UtcDatetime
