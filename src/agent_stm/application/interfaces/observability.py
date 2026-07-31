"""Backend-neutral observability contract for repository adapters."""

from dataclasses import dataclass
from typing import Literal, Protocol

OperationOutcome = Literal["success", "retry", "error"]


@dataclass(frozen=True, slots=True)
class RepositoryOperationEvent:
    """One persistence attempt suitable for metrics, logs, or tracing."""

    backend: str
    operation: str
    outcome: OperationOutcome
    duration_seconds: float
    attempt: int
    error_type: str | None = None


class RepositoryOperationObserver(Protocol):
    """Receive repository operation events without coupling to a vendor."""

    def record(self, event: RepositoryOperationEvent) -> None:
        """Record one event."""


class NoOpRepositoryOperationObserver:
    """Default observer used when the host application supplies no telemetry."""

    def record(self, event: RepositoryOperationEvent) -> None:
        del event
