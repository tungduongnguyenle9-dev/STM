"""Health contracts exposed by the language-model component."""

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class HealthCheckResult:
    name: str
    healthy: bool
    latency_seconds: float
    detail: str | None = None


class HealthCheck(Protocol):
    async def check(self) -> HealthCheckResult:
        """Return a credential-safe readiness result."""
