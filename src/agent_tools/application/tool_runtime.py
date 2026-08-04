"""Bounded execution runtime for application-managed tools."""

import asyncio
import logging
from dataclasses import dataclass
from datetime import UTC, datetime

from agent_tools.domain.exceptions import ToolNotFoundError
from agent_tools.domain.types import (
    ToolExecutionContext,
    ToolInvocation,
    ToolResult,
)

from .tool_registry import ToolRegistry
from .tool_validator import ToolInputValidationError, ToolInputValidator

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class ToolRuntimeConfig:
    max_parallel_calls: int = 4
    default_timeout_seconds: float = 30.0

    def __post_init__(self) -> None:
        if not 1 <= self.max_parallel_calls <= 32:
            raise ValueError("max_parallel_calls must be between 1 and 32")
        if not 0.1 <= self.default_timeout_seconds <= 600:
            raise ValueError("default_timeout_seconds must be between 0.1 and 600")


class ToolRuntime:
    def __init__(
        self,
        registry: ToolRegistry,
        config: ToolRuntimeConfig | None = None,
    ) -> None:
        self._registry = registry
        self._config = config or ToolRuntimeConfig()
        self._semaphore = asyncio.Semaphore(self._config.max_parallel_calls)

    @property
    def registry(self) -> ToolRegistry:
        return self._registry

    async def execute(
        self,
        invocation: ToolInvocation,
        context: ToolExecutionContext,
    ) -> ToolResult:
        called_at = datetime.now(UTC)
        try:
            handler = self._registry.resolve(invocation.tool_name)

            # Validate input before execution (fail-fast)
            try:
                ToolInputValidator.validate(invocation, handler.definition)
            except ToolInputValidationError as validation_error:
                logger.warning(
                    f"Tool input validation failed: {validation_error}",
                    extra={
                        "session_id": context.session_id,
                        "tool_name": invocation.tool_name,
                        "call_id": invocation.call_id,
                    },
                )
                return ToolResult(
                    call_id=invocation.call_id,
                    tool_name=invocation.tool_name,
                    output={
                        "ok": False,
                        "error": "InputValidationError",
                        "message": str(validation_error),
                    },
                    summary=f"{invocation.tool_name}: Invalid input - "
                    f"{str(validation_error)[:100]}",
                    is_error=True,
                    called_at=called_at,
                    completed_at=datetime.now(UTC),
                    error_type="InputValidationError",
                )

            if handler.definition.requires_approval:
                raise PermissionError("Tool execution requires approval")

            timeout = (
                handler.definition.timeout_seconds
                if handler.definition.timeout_seconds is not None
                else self._config.default_timeout_seconds
            )
            async with self._semaphore, asyncio.timeout(timeout):
                output = await handler.execute(invocation, context)
            summary = handler.summarize(output)
            if not summary.strip():
                raise ValueError("Tool summary must be non-empty")
            return ToolResult(
                call_id=invocation.call_id,
                tool_name=invocation.tool_name,
                output=output,
                summary=summary[:2000],
                is_error=False,
                called_at=called_at,
                completed_at=datetime.now(UTC),
            )
        except Exception as error:
            logger.error(
                f"Tool execution failed: {type(error).__name__}: {error}",
                extra={
                    "session_id": context.session_id,
                    "tool_name": invocation.tool_name,
                    "call_id": invocation.call_id,
                },
            )
            return ToolResult(
                call_id=invocation.call_id,
                tool_name=invocation.tool_name,
                output={
                    "ok": False,
                    "error": type(error).__name__,
                },
                summary=f"{invocation.tool_name} failed: {type(error).__name__}",
                is_error=True,
                called_at=called_at,
                completed_at=datetime.now(UTC),
                error_type=type(error).__name__,
            )

    async def execute_group(
        self,
        invocations: tuple[ToolInvocation, ...],
        context: ToolExecutionContext,
    ) -> tuple[ToolResult, ...]:
        if not invocations:
            return ()
        try:
            handlers = [
                self._registry.resolve(invocation.tool_name)
                for invocation in invocations
            ]
        except ToolNotFoundError:
            # Individual execution converts lookup failures into model-readable results.
            results = []
            for invocation in invocations:
                results.append(await self.execute(invocation, context))
            return tuple(results)
        if not all(handler.definition.read_only for handler in handlers):
            results = []
            for invocation in invocations:
                results.append(await self.execute(invocation, context))
            return tuple(results)
        return tuple(
            await asyncio.gather(
                *(self.execute(invocation, context) for invocation in invocations)
            )
        )
