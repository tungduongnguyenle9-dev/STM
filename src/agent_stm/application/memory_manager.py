"""Application facade for short-term memory lifecycle operations."""

from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from typing import TypeVar

from agent_stm.application.interfaces.memory_repository import MemoryRepository
from agent_stm.domain.constraint import Constraint
from agent_stm.domain.conversation_summary import ConversationSummary
from agent_stm.domain.current_task import CurrentTask
from agent_stm.domain.decision_log import DecisionLogItem
from agent_stm.domain.exceptions import MemoryNotFoundError
from agent_stm.domain.open_question import OpenQuestion
from agent_stm.domain.recent_message import RecentMessage
from agent_stm.domain.short_term_memory import ShortTermMemory
from agent_stm.domain.task_state import TaskState
from agent_stm.domain.temporary_fact import TemporaryFact
from agent_stm.domain.tool_execution_group import ToolExecutionGroup
from agent_stm.domain.tool_state import ToolState

_ItemT = TypeVar("_ItemT")


def _merge_bounded(
    existing: Sequence[_ItemT],
    updates: Sequence[_ItemT] | None,
    *,
    identity: Callable[[_ItemT], str],
    max_items: int,
) -> list[_ItemT]:
    """Upsert by stable identity and retain the most recent bounded items."""

    if updates is None:
        return list(existing)

    merged = {identity(item): item for item in existing}

    for item in updates:
        item_id = identity(item)
        merged.pop(item_id, None)
        merged[item_id] = item

    return list(merged.values())[-max_items:]


def _validate_session_id(session_id: str) -> str:
    """Normalize and validate a session identifier."""

    normalized_session_id = session_id.strip()
    if not normalized_session_id:
        raise ValueError("session_id must be a non-empty identifier")
    return normalized_session_id


def _validated_update(
    memory: ShortTermMemory,
    **updates: object,
) -> ShortTermMemory:
    """Create a fully revalidated aggregate containing supplied updates."""

    memory_data = memory.model_dump(mode="python")
    memory_data.update(updates)
    return ShortTermMemory.model_validate(memory_data)


class MemoryManager:
    """Public asynchronous application facade for short-term memory."""

    def __init__(self, repository: MemoryRepository) -> None:
        self._repository = repository

    async def initialize(self, session_id: str) -> ShortTermMemory:
        """Create and persist default memory for a new session."""

        memory = ShortTermMemory(
            session_id=_validate_session_id(session_id),
            last_updated_at=datetime.now(UTC),
        )
        return await self._repository.create(memory)

    async def load(self, session_id: str) -> ShortTermMemory:
        """Load memory for an existing session."""

        return await self._repository.load(_validate_session_id(session_id))

    async def save(self, memory: ShortTermMemory) -> ShortTermMemory:
        """Validate and persist a complete existing aggregate."""

        validated_memory = _validated_update(
            memory,
            last_updated_at=datetime.now(UTC),
        )
        return await self._repository.save(
            validated_memory,
            expected_revision=validated_memory.revision,
        )

    async def pre_reasoning_update(
        self,
        session_id: str,
        user_message: RecentMessage,
        *,
        user_goal: str | None = None,
        current_task: CurrentTask | None = None,
        task_state: TaskState | None = None,
        constraint_updates: Sequence[Constraint] | None = None,
        temporary_fact_updates: Sequence[TemporaryFact] | None = None,
        open_question_updates: Sequence[OpenQuestion] | None = None,
    ) -> ShortTermMemory:
        """Apply caller-supplied state required before reasoning."""

        memory = await self.load(session_id)
        updated_memory = _validated_update(
            memory,
            user_goal=memory.user_goal if user_goal is None else user_goal,
            current_task=(
                memory.current_task if current_task is None else current_task
            ),
            recent_messages=_merge_bounded(
                memory.recent_messages,
                [user_message],
                identity=lambda message: message.message_id,
                max_items=10,
            ),
            task_state=memory.task_state if task_state is None else task_state,
            constraints=_merge_bounded(
                memory.constraints,
                constraint_updates,
                identity=lambda constraint: constraint.constraint_id,
                max_items=20,
            ),
            temporary_facts=_merge_bounded(
                memory.temporary_facts,
                temporary_fact_updates,
                identity=lambda fact: fact.fact_id,
                max_items=20,
            ),
            open_questions=_merge_bounded(
                memory.open_questions,
                open_question_updates,
                identity=lambda question: question.question_id,
                max_items=10,
            ),
            last_updated_at=datetime.now(UTC),
        )
        return await self._repository.save(
            updated_memory,
            expected_revision=memory.revision,
        )

    async def post_reasoning_update(
        self,
        session_id: str,
        assistant_message: RecentMessage,
        *,
        current_task: CurrentTask | None = None,
        task_state: TaskState | None = None,
        tool_state_updates: Sequence[ToolState] | None = None,
        tool_execution_group_updates: (Sequence[ToolExecutionGroup] | None) = None,
        constraint_updates: Sequence[Constraint] | None = None,
        temporary_fact_updates: Sequence[TemporaryFact] | None = None,
        open_question_updates: Sequence[OpenQuestion] | None = None,
        decision_log_updates: Sequence[DecisionLogItem] | None = None,
        conversation_summary: ConversationSummary | None = None,
    ) -> ShortTermMemory:
        """Apply caller-supplied state produced after reasoning."""

        memory = await self.load(session_id)
        updated_memory = _validated_update(
            memory,
            current_task=(
                memory.current_task if current_task is None else current_task
            ),
            conversation_summary=(
                memory.conversation_summary
                if conversation_summary is None
                else conversation_summary
            ),
            recent_messages=_merge_bounded(
                memory.recent_messages,
                [assistant_message],
                identity=lambda message: message.message_id,
                max_items=10,
            ),
            task_state=memory.task_state if task_state is None else task_state,
            tool_state=_merge_bounded(
                memory.tool_state,
                tool_state_updates,
                identity=lambda tool: tool.tool_call_id,
                max_items=5,
            ),
            tool_execution_groups=_merge_bounded(
                memory.tool_execution_groups,
                tool_execution_group_updates,
                identity=lambda group: group.execution_group_id,
                max_items=5,
            ),
            constraints=_merge_bounded(
                memory.constraints,
                constraint_updates,
                identity=lambda constraint: constraint.constraint_id,
                max_items=20,
            ),
            temporary_facts=_merge_bounded(
                memory.temporary_facts,
                temporary_fact_updates,
                identity=lambda fact: fact.fact_id,
                max_items=20,
            ),
            open_questions=_merge_bounded(
                memory.open_questions,
                open_question_updates,
                identity=lambda question: question.question_id,
                max_items=10,
            ),
            decision_log=_merge_bounded(
                memory.decision_log,
                decision_log_updates,
                identity=lambda decision: decision.decision_id,
                max_items=10,
            ),
            last_updated_at=datetime.now(UTC),
        )
        return await self._repository.save(
            updated_memory,
            expected_revision=memory.revision,
        )

    async def reset(self, session_id: str) -> ShortTermMemory:
        """Replace an existing session with default short-term memory state."""

        memory = await self.load(session_id)
        reset_memory = ShortTermMemory(
            session_id=memory.session_id,
            revision=memory.revision,
            last_updated_at=datetime.now(UTC),
        )
        return await self._repository.save(
            reset_memory,
            expected_revision=memory.revision,
        )

    async def delete(self, session_id: str) -> None:
        """Idempotently delete memory using its current revision."""

        normalized_session_id = _validate_session_id(session_id)

        try:
            memory = await self._repository.load(normalized_session_id)
        except MemoryNotFoundError:
            return

        try:
            await self._repository.delete(
                normalized_session_id,
                expected_revision=memory.revision,
            )
        except MemoryNotFoundError:
            return
