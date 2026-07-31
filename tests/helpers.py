"""Shared builders and test doubles for STM tests."""

from copy import deepcopy
from datetime import UTC, datetime

from agent_stm.application.interfaces.memory_repository import MemoryRepository
from agent_stm.domain.current_task import CurrentTask
from agent_stm.domain.exceptions import (
    MemoryAlreadyExistsError,
    MemoryConflictError,
    MemoryNotFoundError,
)
from agent_stm.domain.recent_message import RecentMessage
from agent_stm.domain.short_term_memory import ShortTermMemory
from agent_stm.domain.task_state import TaskState

NOW = datetime(2026, 7, 31, 3, 0, tzinfo=UTC)


def make_message(
    message_id: str,
    *,
    role: str = "user",
    content: str | None = None,
) -> RecentMessage:
    return RecentMessage(
        message_id=message_id,
        role=role,
        content=content or f"content-{message_id}",
        created_at=NOW,
    )


def make_task(task_id: str = "task-1") -> CurrentTask:
    return CurrentTask(
        task_id=task_id,
        title=f"Task {task_id}",
        created_at=NOW,
        updated_at=NOW,
    )


def make_task_state(task_id: str = "task-1") -> TaskState:
    return TaskState(
        task_id=task_id,
        status="in_progress",
        pending_steps=["step-1"],
        current_step="step-1",
    )


def make_memory(
    session_id: str = "session-1",
    *,
    revision: int = 0,
    with_task: bool = False,
) -> ShortTermMemory:
    values: dict[str, object] = {
        "session_id": session_id,
        "revision": revision,
        "last_updated_at": NOW,
    }
    if with_task:
        values["current_task"] = make_task()
        values["task_state"] = make_task_state()
    return ShortTermMemory(**values)


class InMemoryRepository(MemoryRepository):
    """Faithful in-memory repository test double with optimistic locking."""

    def __init__(self) -> None:
        self.memories: dict[str, ShortTermMemory] = {}
        self.create_calls: list[ShortTermMemory] = []
        self.load_calls: list[str] = []
        self.save_calls: list[tuple[ShortTermMemory, int]] = []
        self.delete_calls: list[tuple[str, int]] = []

    @staticmethod
    def _copy(memory: ShortTermMemory) -> ShortTermMemory:
        return deepcopy(memory)

    async def create(self, memory: ShortTermMemory) -> ShortTermMemory:
        self.create_calls.append(self._copy(memory))
        if memory.revision != 0:
            raise MemoryConflictError(
                memory.session_id,
                expected_revision=0,
                actual_revision=memory.revision,
            )
        if memory.session_id in self.memories:
            raise MemoryAlreadyExistsError(memory.session_id)
        self.memories[memory.session_id] = self._copy(memory)
        return self._copy(memory)

    async def load(self, session_id: str) -> ShortTermMemory:
        self.load_calls.append(session_id)
        try:
            return self._copy(self.memories[session_id])
        except KeyError as error:
            raise MemoryNotFoundError(session_id) from error

    async def save(
        self,
        memory: ShortTermMemory,
        *,
        expected_revision: int,
    ) -> ShortTermMemory:
        self.save_calls.append((self._copy(memory), expected_revision))
        try:
            stored = self.memories[memory.session_id]
        except KeyError as error:
            raise MemoryNotFoundError(memory.session_id) from error

        if stored.revision != expected_revision or memory.revision != expected_revision:
            raise MemoryConflictError(
                memory.session_id,
                expected_revision=expected_revision,
                actual_revision=stored.revision,
            )

        values = memory.model_dump(mode="python")
        values["revision"] = expected_revision + 1
        persisted = ShortTermMemory.model_validate(values)
        self.memories[memory.session_id] = self._copy(persisted)
        return self._copy(persisted)

    async def delete(
        self,
        session_id: str,
        *,
        expected_revision: int,
    ) -> None:
        self.delete_calls.append((session_id, expected_revision))
        try:
            stored = self.memories[session_id]
        except KeyError as error:
            raise MemoryNotFoundError(session_id) from error
        if stored.revision != expected_revision:
            raise MemoryConflictError(
                session_id,
                expected_revision=expected_revision,
                actual_revision=stored.revision,
            )
        del self.memories[session_id]
