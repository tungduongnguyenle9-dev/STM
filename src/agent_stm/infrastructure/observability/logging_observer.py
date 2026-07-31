"""Standard-library logging observer for persistence events."""

import logging

from agent_stm.application.interfaces.observability import (
    RepositoryOperationEvent,
)


class LoggingRepositoryOperationObserver:
    """Emit structured repository events through Python logging."""

    def __init__(self, logger: logging.Logger | None = None) -> None:
        self._logger = logger or logging.getLogger("agent_stm.repository")

    def record(self, event: RepositoryOperationEvent) -> None:
        level = (
            logging.ERROR
            if event.outcome == "error"
            else logging.WARNING
            if event.outcome == "retry"
            else logging.DEBUG
        )
        self._logger.log(
            level,
            "STM repository operation",
            extra={
                "stm_backend": event.backend,
                "stm_operation": event.operation,
                "stm_outcome": event.outcome,
                "stm_duration_seconds": event.duration_seconds,
                "stm_attempt": event.attempt,
                "stm_error_type": event.error_type,
            },
        )
