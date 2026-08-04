"""Contract implemented by application-managed tools."""

from typing import Protocol

from agent_tools.domain.types import (
    JSONValue,
    ToolDefinition,
    ToolExecutionContext,
    ToolInvocation,
)


class ToolHandler(Protocol):
    @property
    def definition(self) -> ToolDefinition:
        """Return the immutable model-facing definition."""

    async def execute(
        self,
        invocation: ToolInvocation,
        context: ToolExecutionContext,
    ) -> JSONValue:
        """Validate arguments and execute one tool call."""

    def summarize(self, output: JSONValue) -> str:
        """Return a bounded reasoning-level result without exposing raw payloads."""
