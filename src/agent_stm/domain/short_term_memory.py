"""Aggregate root for complete session-scoped short-term memory."""

from typing import Self

from pydantic import Field, model_validator

from .base import DomainModel
from .constraint import Constraint
from .conversation_summary import ConversationSummary
from .current_task import CurrentTask
from .decision_log import DecisionLogItem
from .enums import FactStatus
from .limits import (
    MAX_CONSTRAINTS,
    MAX_DECISION_LOG_ITEMS,
    MAX_OPEN_QUESTIONS,
    MAX_RECENT_MESSAGES,
    MAX_TEMPORARY_FACTS,
    MAX_TOOL_EXECUTION_GROUPS,
    MAX_TOOL_STATES,
)
from .open_question import OpenQuestion
from .recent_message import RecentMessage
from .schema import CURRENT_SCHEMA_VERSION
from .task_state import TaskState
from .temporary_fact import TemporaryFact
from .tool_execution_group import ToolExecutionGroup
from .tool_state import ToolState
from .types import Identifier, UtcDatetime


class ShortTermMemory(DomainModel):
    """Complete short-term memory aggregate for one session."""

    session_id: Identifier
    schema_version: int = Field(
        default=CURRENT_SCHEMA_VERSION,
        ge=1,
        le=CURRENT_SCHEMA_VERSION,
        strict=True,
    )
    revision: int = Field(
        default=0,
        ge=0,
        le=9_007_199_254_740_991,
        strict=True,
    )

    user_goal: str | None = Field(default=None, min_length=1, max_length=1000)

    current_task: CurrentTask | None = None

    conversation_summary: ConversationSummary | None = None

    recent_messages: list[RecentMessage] = Field(
        default_factory=list,
        max_length=MAX_RECENT_MESSAGES,
        description="Keep only the latest relevant messages.",
    )

    task_state: TaskState = Field(default_factory=TaskState)

    tool_state: list[ToolState] = Field(
        default_factory=list,
        max_length=MAX_TOOL_STATES,
        description="Keep only the latest relevant tool calls.",
    )

    tool_execution_groups: list[ToolExecutionGroup] = Field(
        default_factory=list,
        max_length=MAX_TOOL_EXECUTION_GROUPS,
        description="Track groups of parallel or related tool calls.",
    )

    constraints: list[Constraint] = Field(
        default_factory=list,
        max_length=MAX_CONSTRAINTS,
    )

    temporary_facts: list[TemporaryFact] = Field(
        default_factory=list,
        max_length=MAX_TEMPORARY_FACTS,
    )

    open_questions: list[OpenQuestion] = Field(
        default_factory=list,
        max_length=MAX_OPEN_QUESTIONS,
    )

    decision_log: list[DecisionLogItem] = Field(
        default_factory=list,
        max_length=MAX_DECISION_LOG_ITEMS,
    )

    last_updated_at: UtcDatetime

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

    @model_validator(mode="after")
    def validate_collection_identities(self) -> Self:
        """Reject ambiguous aggregates with duplicate stable identifiers."""

        identities = {
            "recent_messages": [message.message_id for message in self.recent_messages],
            "tool_state": [tool.tool_call_id for tool in self.tool_state],
            "tool_execution_groups": [
                group.execution_group_id for group in self.tool_execution_groups
            ],
            "constraints": [
                constraint.constraint_id for constraint in self.constraints
            ],
            "temporary_facts": [fact.fact_id for fact in self.temporary_facts],
            "open_questions": [
                question.question_id for question in self.open_questions
            ],
            "decision_log": [decision.decision_id for decision in self.decision_log],
        }
        for field_name, item_ids in identities.items():
            if len(item_ids) != len(set(item_ids)):
                raise ValueError(f"{field_name} must contain unique identifiers")
        return self
