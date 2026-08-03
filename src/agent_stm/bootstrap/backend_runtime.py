"""Runtime objects produced by an STM persistence backend."""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from agent_stm.application.health import HealthCheck
from agent_stm.application.interfaces.memory_repository import MemoryRepository

AsyncShutdownHook = Callable[[], Awaitable[None]]


@dataclass(frozen=True, slots=True)
class STMBackendRuntime:
    """Backend-neutral resources required to assemble one STM component."""

    repository: MemoryRepository
    health_check: HealthCheck
    shutdown_hooks: tuple[AsyncShutdownHook, ...] = ()
