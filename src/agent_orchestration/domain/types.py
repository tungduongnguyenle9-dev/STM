"""Provider-neutral values for one agent conversation turn."""

from dataclasses import dataclass

from agent_llm.domain.types import TokenUsage
from agent_tools.domain.types import ToolResult


@dataclass(frozen=True, slots=True)
class RunTurnCommand:
    session_id: str
    user_input: str

    def __post_init__(self) -> None:
        if not self.session_id.strip():
            raise ValueError("session_id must be non-empty")
        if not self.user_input.strip():
            raise ValueError("user_input must be non-empty")


@dataclass(frozen=True, slots=True)
class TurnResult:
    session_id: str
    response: str
    memory_revision: int
    model: str
    usage: TokenUsage
    tool_results: tuple[ToolResult, ...] = ()
