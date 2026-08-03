"""STM component health contract exposed to a host Agent Platform."""

from dataclasses import dataclass
from time import perf_counter
from typing import Protocol


@dataclass(frozen=True, slots=True)
class HealthCheckResult:
    """Credential-safe result of one component or dependency health check."""

    name: str
    healthy: bool
    latency_seconds: float
    detail: str | None = None


class HealthCheck(Protocol):
    """Structural contract for one asynchronous health check."""

    async def check(self) -> HealthCheckResult:
        """Return component or dependency health without operational errors."""


class STMHealthCheck:
    """Expose one STM-level result while hiding its backend health probe.

    STM owns the rules that determine whether its persistence capability is
    usable. A host Agent Platform can aggregate this single result with health
    checks exported by the LLM gateway, tool runtime, and other components.
    """

    def __init__(self, dependency_check: HealthCheck) -> None:
        self._dependency_check = dependency_check

    async def check(self) -> HealthCheckResult:
        started_at = perf_counter()
        try:
            dependency = await self._dependency_check.check()
        except Exception as error:
            return HealthCheckResult(
                name="stm",
                healthy=False,
                latency_seconds=perf_counter() - started_at,
                detail=f"DependencyCheck{type(error).__name__}",
            )

        detail = None
        if not dependency.healthy:
            detail = f"{dependency.name}: {dependency.detail or 'unhealthy'}"
        return HealthCheckResult(
            name="stm",
            healthy=dependency.healthy,
            latency_seconds=perf_counter() - started_at,
            detail=detail,
        )
