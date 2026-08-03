"""Owned STM resources and lifecycle."""

from collections.abc import Sequence

from agent_stm.application.health import HealthCheck
from agent_stm.application.memory_manager import MemoryManager

from .backend_runtime import AsyncShutdownHook


class STMContainer:
    """STM composition result and owner of its infrastructure resources."""

    def __init__(
        self,
        *,
        memory_manager: MemoryManager,
        health_check: HealthCheck,
        shutdown_hooks: Sequence[AsyncShutdownHook] = (),
    ) -> None:
        self.memory_manager = memory_manager
        self._health_check = health_check
        self._shutdown_hooks = list(shutdown_hooks)
        self._closed = False
        self._close_started = False

    @property
    def health_check(self) -> HealthCheck:
        """Return the STM-level check for host-side health aggregation."""

        if self._close_started:
            raise RuntimeError("STM container is closed")
        return self._health_check

    async def close(self) -> None:
        if self._closed:
            return
        self._close_started = True
        errors: list[Exception] = []
        failed_hooks: list[AsyncShutdownHook] = []
        for shutdown_hook in reversed(self._shutdown_hooks):
            try:
                await shutdown_hook()
            except Exception as error:
                errors.append(error)
                failed_hooks.append(shutdown_hook)
        self._shutdown_hooks = list(reversed(failed_hooks))
        self._closed = not self._shutdown_hooks
        if errors:
            raise ExceptionGroup(
                "Failed to close STM resources",
                errors,
            )

    async def __aenter__(self) -> "STMContainer":
        if self._close_started:
            raise RuntimeError("STM container is closed")
        return self

    async def __aexit__(
        self,
        exc_type: object,
        exc_value: object,
        traceback: object,
    ) -> None:
        del exc_type, traceback
        try:
            await self.close()
        except Exception as close_error:
            if isinstance(exc_value, Exception):
                raise ExceptionGroup(
                    "STM operation and resource cleanup both failed",
                    [exc_value, close_error],
                ) from None
            raise
