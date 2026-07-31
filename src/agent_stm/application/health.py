"""Backend-neutral readiness reporting."""

import asyncio
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class HealthCheckResult:
    """Result of one dependency health check."""

    name: str
    healthy: bool
    latency_seconds: float
    detail: str | None = None


@dataclass(frozen=True, slots=True)
class ReadinessReport:
    """Aggregated readiness state for the STM component."""

    checks: tuple[HealthCheckResult, ...]

    @property
    def ready(self) -> bool:
        return bool(self.checks) and all(check.healthy for check in self.checks)


class HealthCheck(Protocol):
    """Check one runtime dependency."""

    async def check(self) -> HealthCheckResult:
        """Return dependency health without raising operational errors."""


class HealthService:
    """Run all registered dependency checks."""

    def __init__(self, checks: tuple[HealthCheck, ...]) -> None:
        self._checks = checks

    async def readiness(self) -> ReadinessReport:
        results = await asyncio.gather(*(check.check() for check in self._checks))
        return ReadinessReport(checks=tuple(results))
