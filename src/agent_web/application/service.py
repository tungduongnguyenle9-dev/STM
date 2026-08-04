"""Application service adapting the composed platform to chat operations."""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from typing import Literal, cast

from agent_orchestration import AgentRunner, RunTurnCommand
from agent_stm.application.health import HealthCheck
from agent_stm.application.memory_manager import MemoryManager

from .models import (
    ChatReply,
    ConversationMessage,
    HealthSnapshot,
    SessionSnapshot,
    ToolActivity,
)


@dataclass(slots=True)
class _LockEntry:
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    users: int = 0


class _SessionLockPool:
    """Serialize turns per session without serializing unrelated sessions."""

    def __init__(self) -> None:
        self._guard = asyncio.Lock()
        self._entries: dict[str, _LockEntry] = {}

    @asynccontextmanager
    async def hold(self, session_id: str) -> AsyncIterator[None]:
        async with self._guard:
            entry = self._entries.setdefault(session_id, _LockEntry())
            entry.users += 1
        try:
            async with entry.lock:
                yield
        finally:
            async with self._guard:
                entry.users -= 1
                if entry.users == 0:
                    self._entries.pop(session_id, None)


class PlatformChatService:
    """Expose a small UI-focused facade over the composed agent platform."""

    def __init__(
        self,
        *,
        agent_runner: AgentRunner,
        memory_manager: MemoryManager,
        health_check: HealthCheck,
    ) -> None:
        self._agent_runner = agent_runner
        self._memory_manager = memory_manager
        self._health_check = health_check
        self._session_locks = _SessionLockPool()

    async def send_message(self, session_id: str, message: str) -> ChatReply:
        async with self._session_locks.hold(session_id):
            result = await self._agent_runner.run_turn(
                RunTurnCommand(session_id=session_id, user_input=message)
            )
        return ChatReply(
            session_id=result.session_id,
            response=result.response,
            model=result.model,
            memory_revision=result.memory_revision,
            input_tokens=result.usage.input_tokens,
            output_tokens=result.usage.output_tokens,
            total_tokens=result.usage.total_tokens,
            tools=tuple(
                ToolActivity(
                    name=tool.tool_name,
                    summary=tool.summary,
                    is_error=tool.is_error,
                )
                for tool in result.tool_results
            ),
        )

    async def get_session(self, session_id: str) -> SessionSnapshot:
        async with self._session_locks.hold(session_id):
            memory = await self._memory_manager.load(session_id)
        return SessionSnapshot(
            session_id=memory.session_id,
            revision=memory.revision,
            messages=tuple(
                ConversationMessage(
                    role=cast(
                        Literal["user", "assistant", "system", "tool"],
                        message.role,
                    ),
                    content=message.content,
                    created_at=message.created_at,
                )
                for message in memory.recent_messages
            ),
        )

    async def reset_session(self, session_id: str) -> None:
        async with self._session_locks.hold(session_id):
            await self._memory_manager.delete(session_id)

    async def health(self) -> HealthSnapshot:
        result = await self._health_check.check()
        return HealthSnapshot(
            ready=result.healthy,
            component=result.name,
            latency_ms=round(result.latency_seconds * 1_000, 2),
            detail=result.detail,
        )
