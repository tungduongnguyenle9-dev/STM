"""Owned application resources and lifecycle."""

from collections.abc import Sequence
from typing import Protocol

from agent_stm.application.health import HealthService, ReadinessReport
from agent_stm.application.memory_manager import MemoryManager


class AsyncCloseable(Protocol):
    async def aclose(self) -> None:
        """Release the resource."""


class ApplicationContainer:
    """Composition result and owner of infrastructure resource lifecycle."""

    def __init__(
        self,
        *,
        memory_manager: MemoryManager,
        health_service: HealthService,
        resources: Sequence[AsyncCloseable],
    ) -> None:
        self.memory_manager = memory_manager
        self._health_service = health_service
        self._resources = tuple(resources)
        self._closed = False

    async def readiness(self) -> ReadinessReport:
        if self._closed:
            raise RuntimeError("Application container is closed")
        return await self._health_service.readiness()

    async def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        errors: list[Exception] = []
        for resource in reversed(self._resources):
            try:
                await resource.aclose()
            except Exception as error:
                errors.append(error)
        if errors:
            raise ExceptionGroup(
                "Failed to close application resources",
                errors,
            )

    async def __aenter__(self) -> "ApplicationContainer":
        if self._closed:
            raise RuntimeError("Application container is closed")
        return self

    async def __aexit__(
        self,
        exc_type: object,
        exc_value: object,
        traceback: object,
    ) -> None:
        await self.close()
