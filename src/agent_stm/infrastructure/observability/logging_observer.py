"""Standard-library logging observer for persistence events."""

import logging

from agent_stm.application.interfaces.observability import (
    RepositoryOperationEvent,
)


class LoggingRepositoryOperationObserver:
    """Emit structured events through host-configured Python logging.

    This adapter does not install handlers or configure an exporter. A complete
    Agent Platform may inject another observer for production metrics/tracing.
    """

    def __init__(self, logger: logging.Logger | None = None) -> None:
        self._logger = logger or logging.getLogger("agent_stm.repository")

    def record(self, event: RepositoryOperationEvent) -> None:
        level = (
            logging.ERROR
            if event.outcome == "error"
            else logging.WARNING
            if event.outcome in {"retry", "conflict"}
            else logging.DEBUG
        )
        self._logger.log(
            level,
            (
                "STM persistence event: backend=%s operation=%s "
                "phase=%s outcome=%s attempt=%d duration_seconds=%.6f "
                "error_type=%s"
            ),
            event.backend,
            event.operation,
            event.phase,
            event.outcome,
            event.attempt,
            event.duration_seconds,
            event.error_type or "-",
            extra={
                "stm_backend": event.backend,
                "stm_operation": event.operation,
                "stm_phase": event.phase,
                "stm_outcome": event.outcome,
                "stm_duration_seconds": event.duration_seconds,
                "stm_attempt": event.attempt,
                "stm_error_type": event.error_type,
            },
        )
