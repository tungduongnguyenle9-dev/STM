"""Provider-neutral agent-loop settings."""

import os
from dataclasses import dataclass

from agent_llm.domain.types import ReasoningEffort

_DEFAULT_SYSTEM_PROMPT = (
    "You are a reliable assistant. Use available tools when they provide "
    "fresher or more accurate information. Never invent tool results."
)


@dataclass(frozen=True, slots=True)
class AgentSettings:
    instructions: str = ""
    max_reasoning_rounds: int = 8
    max_tool_calls_per_round: int = 10
    max_output_tokens: int = 4096
    reasoning_effort: ReasoningEffort = "medium"

    def __post_init__(self) -> None:
        instructions = (
            self.instructions.strip()
            or os.getenv("AGENT_SYSTEM_PROMPT", _DEFAULT_SYSTEM_PROMPT).strip()
        )
        if not instructions:
            raise ValueError("Agent instructions must be non-empty")
        
        object.__setattr__(self, "instructions", instructions)
        
        if not 1 <= self.max_reasoning_rounds <= 32:
            raise ValueError("max_reasoning_rounds must be between 1 and 32")
        if not 1 <= self.max_tool_calls_per_round <= 10:
            raise ValueError("max_tool_calls_per_round must be between 1 and 10")
