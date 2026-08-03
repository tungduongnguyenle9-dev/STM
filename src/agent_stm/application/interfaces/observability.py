"""STM-owned observability events and ports for repository adapters.

The host Agent Platform may provide exporters and telemetry configuration by
injecting an implementation of ``RepositoryOperationObserver``. STM owns the
event semantics but does not configure a vendor or global telemetry pipeline.
"""

from dataclasses import dataclass
from typing import Literal, Protocol

OperationOutcome = Literal[
    "success",
    "retry",
    "error",
    "not_found",
    "already_exists",
    "conflict",
]
OperationPhase = Literal["backend", "repository"]


@dataclass(frozen=True, slots=True)
class RepositoryOperationEvent:
    """One persistence attempt suitable for metrics, logs, or tracing."""

    backend: str
    operation: str
    outcome: OperationOutcome
    duration_seconds: float
    attempt: int
    error_type: str | None = None
    phase: OperationPhase = "repository"


class RepositoryOperationObserver(Protocol):
    """Receive STM repository events without coupling STM to an exporter."""

    def record(self, event: RepositoryOperationEvent) -> None:
        """Record one event."""


class NoOpRepositoryOperationObserver:
    """Default observer used when the host application supplies no telemetry."""

    def record(self, event: RepositoryOperationEvent) -> None:
        del event
