"""Backend-neutral factory for the language-model component."""

from collections.abc import Awaitable, Callable
from typing import TypeAlias

from agent_llm.application.llm_service import LLMService
from agent_llm.configuration import BaseLLMBackendConfig

from .backend_runtime import LLMBackendRuntime
from .container import LLMContainer

LLMBackendCreator: TypeAlias = Callable[
    [BaseLLMBackendConfig], Awaitable[LLMBackendRuntime]
]
RegistryEntry: TypeAlias = tuple[type[BaseLLMBackendConfig], LLMBackendCreator]


class LLMFactory:
    """Create an LLM container from an explicitly registered provider."""

    def __init__(self) -> None:
        self._registry: dict[str, RegistryEntry] = {}

    def register(
        self,
        *,
        provider: str,
        config_class: type[BaseLLMBackendConfig],
        creator_func: LLMBackendCreator,
    ) -> None:
        normalized = provider.strip()
        if not normalized:
            raise ValueError("LLM provider must be non-empty")
        if normalized in self._registry:
            raise ValueError(f"LLM provider already registered: {normalized}")
        self._registry[normalized] = (config_class, creator_func)

    async def create(self, config: BaseLLMBackendConfig) -> LLMContainer:
        if not isinstance(config, BaseLLMBackendConfig):
            raise TypeError("config must be an instance of BaseLLMBackendConfig")
        entry = self._registry.get(config.provider)
        if entry is None:
            raise ValueError(f"Unsupported LLM provider: {config.provider}")
        config_class, creator = entry
        if not isinstance(config, config_class):
            raise TypeError(
                f"{config.provider} requires {config_class.__name__}, "
                f"got {type(config).__name__}"
            )
        runtime = await creator(config)
        return LLMContainer(
            llm_service=LLMService(runtime.provider),
            health_check=runtime.health_check,
            shutdown_hooks=runtime.shutdown_hooks,
        )
