"""Owned LLM resources and lifecycle."""

from collections.abc import Sequence

from agent_llm.application.health import HealthCheck
from agent_llm.application.llm_service import LLMService

from .backend_runtime import AsyncShutdownHook


class LLMContainer:
    def __init__(
        self,
        *,
        llm_service: LLMService,
        health_check: HealthCheck,
        shutdown_hooks: Sequence[AsyncShutdownHook] = (),
    ) -> None:
        self.llm_service = llm_service
        self._health_check = health_check
        self._shutdown_hooks = list(shutdown_hooks)
        self._closed = False

    @property
    def health_check(self) -> HealthCheck:
        if self._closed:
            raise RuntimeError("LLM container is closed")
        return self._health_check

    async def close(self) -> None:
        if self._closed:
            return
        errors: list[Exception] = []
        for hook in reversed(self._shutdown_hooks):
            try:
                await hook()
            except Exception as error:
                errors.append(error)
        if errors:
            raise ExceptionGroup("Failed to close LLM resources", errors)
        self._closed = True

    async def __aenter__(self) -> "LLMContainer":
        if self._closed:
            raise RuntimeError("LLM container is closed")
        return self

    async def __aexit__(
        self,
        exc_type: object,
        exc_value: object,
        traceback: object,
    ) -> None:
        del exc_type, exc_value, traceback
        await self.close()
