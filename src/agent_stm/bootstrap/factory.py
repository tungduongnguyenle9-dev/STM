"""Backend-neutral factory for the STM component."""

from collections.abc import Awaitable, Callable
from typing import TypeAlias

from agent_stm.application.health import STMHealthCheck
from agent_stm.application.interfaces.observability import (
    RepositoryOperationObserver,
)
from agent_stm.application.memory_manager import MemoryManager
from agent_stm.configuration.base import BaseSTMBackendConfig

from .backend_runtime import STMBackendRuntime
from .container import STMContainer

STMBackendCreator: TypeAlias = Callable[
    [BaseSTMBackendConfig, RepositoryOperationObserver | None],
    Awaitable[STMBackendRuntime],
]
RegistryEntry: TypeAlias = tuple[
    type[BaseSTMBackendConfig],
    STMBackendCreator,
]


class STMFactory:
    """Create STM containers through explicitly registered backend adapters.

    Each factory instance owns its registry. This avoids global mutable state and
    makes enabled backends an explicit choice of the host composition root.
    """

    def __init__(self) -> None:
        self._registry: dict[str, RegistryEntry] = {}

    def register(
        self,
        *,
        provider: str,
        config_class: type[BaseSTMBackendConfig],
        creator_func: STMBackendCreator,
    ) -> None:
        """Register one backend creator for this factory instance."""

        normalized_provider = provider.strip()
        if not normalized_provider:
            raise ValueError("STM backend provider must be non-empty")
        if normalized_provider in self._registry:
            raise ValueError(
                f"STM backend provider already registered: {normalized_provider}"
            )
        self._registry[normalized_provider] = (config_class, creator_func)

    async def create(
        self,
        config: BaseSTMBackendConfig,
        *,
        observer: RepositoryOperationObserver | None = None,
    ) -> STMContainer:
        """Create one STM container from a registered backend config."""

        if not isinstance(config, BaseSTMBackendConfig):
            raise TypeError("config must be an instance of BaseSTMBackendConfig")

        entry = self._registry.get(config.provider)
        if entry is None:
            raise ValueError(f"Unsupported STM backend provider: {config.provider}")

        config_class, creator_func = entry
        if not isinstance(config, config_class):
            raise TypeError(
                f"{config.provider} requires {config_class.__name__}, "
                f"got {type(config).__name__}"
            )

        runtime = await creator_func(config, observer)
        return STMContainer(
            memory_manager=MemoryManager(runtime.repository),
            health_check=STMHealthCheck(runtime.health_check),
            shutdown_hooks=runtime.shutdown_hooks,
        )
