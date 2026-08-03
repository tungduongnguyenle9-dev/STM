"""Redis readiness check."""

from time import perf_counter
from uuid import uuid4

from redis.asyncio import Redis
from redis.exceptions import RedisError

from agent_stm.application.health import HealthCheckResult


class RedisHealthCheck:
    """Check Redis availability and the commands required by the repository."""

    def __init__(self, redis: Redis, *, key_prefix: str = "agent-stm:health:") -> None:
        self._redis = redis
        self._key_prefix = key_prefix

    async def check(self) -> HealthCheckResult:
        started_at = perf_counter()
        probe_key = f"{self._key_prefix}__readiness__:{uuid4().hex}"
        probe_value = uuid4().hex.encode()
        created = False
        healthy = False
        detail: str | None = None
        try:
            if not await self._redis.ping():
                detail = "PING returned a false response"
            else:
                created = bool(
                    await self._redis.set(
                        probe_key,
                        probe_value,
                        px=5_000,
                        nx=True,
                    )
                )
                if not created:
                    detail = "Capability probe key could not be created"
                elif await self._redis.get(probe_key) != probe_value:
                    detail = "GET capability probe returned an unexpected value"
                elif (
                    await self._redis.eval(
                        'return redis.call("GET", KEYS[1])',
                        1,
                        probe_key,
                    )
                    != probe_value
                ):
                    detail = "EVAL capability probe returned an unexpected value"
                else:
                    healthy = True
        except RedisError as error:
            detail = type(error).__name__
        finally:
            if created:
                try:
                    deleted = await self._redis.delete(probe_key)
                    if not deleted:
                        healthy = False
                        detail = "Capability probe key cleanup failed"
                except RedisError as error:
                    healthy = False
                    detail = f"Cleanup{type(error).__name__}"

        return HealthCheckResult(
            name="redis",
            healthy=healthy,
            latency_seconds=perf_counter() - started_at,
            detail=detail,
        )
