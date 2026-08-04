"""Transport-neutral values exposed by the local chat application service."""

from dataclasses import dataclass
from datetime import datetime
from typing import Literal


@dataclass(frozen=True, slots=True)
class ToolActivity:
    name: str
    summary: str
    is_error: bool


@dataclass(frozen=True, slots=True)
class ConversationMessage:
    role: Literal["user", "assistant", "system", "tool"]
    content: str
    created_at: datetime


@dataclass(frozen=True, slots=True)
class ChatReply:
    session_id: str
    response: str
    model: str
    memory_revision: int
    input_tokens: int
    output_tokens: int
    total_tokens: int
    tools: tuple[ToolActivity, ...] = ()


@dataclass(frozen=True, slots=True)
class SessionSnapshot:
    session_id: str
    revision: int
    messages: tuple[ConversationMessage, ...]


@dataclass(frozen=True, slots=True)
class HealthSnapshot:
    ready: bool
    component: str
    latency_ms: float
    detail: str | None = None
