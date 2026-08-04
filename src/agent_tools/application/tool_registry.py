"""Explicit instance-local registry of real tool handlers."""

from agent_tools.application.interfaces.tool_handler import ToolHandler
from agent_tools.domain.exceptions import ToolNotFoundError, ToolRegistrationError
from agent_tools.domain.types import ToolDefinition


class ToolRegistry:
    def __init__(self) -> None:
        self._handlers: dict[str, ToolHandler] = {}
        self._sealed = False

    def register(self, handler: ToolHandler) -> None:
        if self._sealed:
            raise ToolRegistrationError("Tool registry is sealed")
        name = handler.definition.name
        if name in self._handlers:
            raise ToolRegistrationError(f"Tool already registered: {name}")
        self._handlers[name] = handler

    def seal(self) -> None:
        self._sealed = True

    def definitions(self) -> tuple[ToolDefinition, ...]:
        return tuple(handler.definition for handler in self._handlers.values())

    def resolve(self, name: str) -> ToolHandler:
        try:
            return self._handlers[name]
        except KeyError as error:
            raise ToolNotFoundError(f"Unknown tool: {name}") from error
