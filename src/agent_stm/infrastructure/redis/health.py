"""Redis readiness check."""

from time import perf_counter

from redis.asyncio import Redis
from redis.exceptions import RedisError

from agent_stm.application.health import HealthCheckResult


class RedisHealthCheck:
    """Check Redis availability without leaking credentials or endpoints."""

    def __init__(self, redis: Redis) -> None:
        self._redis = redis

    async def check(self) -> HealthCheckResult:
        started_at = perf_counter()
        try:
            healthy = bool(await self._redis.ping())
            return HealthCheckResult(
                name="redis",
                healthy=healthy,
                latency_seconds=perf_counter() - started_at,
                detail=None if healthy else "PING returned a false response",
            )
        except RedisError as error:
            return HealthCheckResult(
                name="redis",
                healthy=False,
                latency_seconds=perf_counter() - started_at,
                detail=type(error).__name__,
            )
