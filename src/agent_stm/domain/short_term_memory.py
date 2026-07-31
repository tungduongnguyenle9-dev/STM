"""Aggregate root for complete session-scoped short-term memory."""

from datetime import datetime
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .constraint import Constraint
from .conversation_summary import ConversationSummary
from .current_task import CurrentTask
from .decision_log import DecisionLogItem
from .enums import FactStatus
from .open_question import OpenQuestion
from .recent_message import RecentMessage
from .schema import CURRENT_SCHEMA_VERSION
from .task_state import TaskState
from .temporary_fact import TemporaryFact
from .tool_execution_group import ToolExecutionGroup
from .tool_state import ToolState


class ShortTermMemory(BaseModel):
    """Complete short-term memory aggregate for one session."""

    session_id: str
    schema_version: int = Field(
        default=CURRENT_SCHEMA_VERSION,
        ge=1,
        le=CURRENT_SCHEMA_VERSION,
    )
    revision: int = Field(default=0, ge=0)

    user_goal: str | None = Field(default=None, max_length=1000)

    current_task: CurrentTask | None = None

    conversation_summary: ConversationSummary | None = None

    recent_messages: list[RecentMessage] = Field(
        default_factory=list,
        max_length=10,
        description="Keep only the latest relevant messages.",
    )

    task_state: TaskState = Field(default_factory=TaskState)

    tool_state: list[ToolState] = Field(
        default_factory=list,
        max_length=5,
        description="Keep only the latest relevant tool calls.",
    )

    tool_execution_groups: list[ToolExecutionGroup] = Field(
        default_factory=list,
        max_length=5,
        description="Track groups of parallel or related tool calls.",
    )

    constraints: list[Constraint] = Field(
        default_factory=list,
        max_length=20,
    )

    temporary_facts: list[TemporaryFact] = Field(
        default_factory=list,
        max_length=20,
    )

    open_questions: list[OpenQuestion] = Field(
        default_factory=list,
        max_length=10,
    )

    decision_log: list[DecisionLogItem] = Field(
        default_factory=list,
        max_length=10,
    )

    last_updated_at: datetime

    model_config = ConfigDict(
        use_enum_values=True,
        str_strip_whitespace=True,
        json_schema_extra={
            "serialization_format": "JSON",
            "encoding": "UTF-8",
            "timezone": "UTC",
        },
    )

    @model_validator(mode="after")
    def validate_current_task_consistency(self) -> Self:
        """Validate consistency between current task and task state identity."""

        if self.current_task is None:
            if self.task_state.task_id is not None:
                raise ValueError(
                    "task_state.task_id must be None when current_task is None"
                )
            return self

        if self.task_state.task_id != self.current_task.task_id:
            raise ValueError("task_state.task_id must match current_task.task_id")

        return self

    @model_validator(mode="after")
    def validate_active_temporary_facts(self) -> Self:
        """Prevent duplicate active facts for the same key and task."""

        active_fact_keys: set[tuple[str, str | None]] = set()

        for fact in self.temporary_facts:
            if fact.status != FactStatus.ACTIVE:
                continue

            identity = (fact.key, fact.related_task_id)

            if identity in active_fact_keys:
                raise ValueError(
                    "temporary_facts must not contain multiple active facts "
                    "with the same key and related_task_id"
                )

            active_fact_keys.add(identity)

        return self
