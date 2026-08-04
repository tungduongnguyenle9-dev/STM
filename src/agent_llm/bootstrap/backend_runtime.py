"""Runtime objects produced by one LLM provider adapter."""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from agent_llm.application.health import HealthCheck
from agent_llm.application.interfaces.llm_provider import LLMProvider

AsyncShutdownHook = Callable[[], Awaitable[None]]


@dataclass(frozen=True, slots=True)
class LLMBackendRuntime:
    provider: LLMProvider
    health_check: HealthCheck
    shutdown_hooks: tuple[AsyncShutdownHook, ...] = ()
