"""Redis backend registration and runtime construction."""

from redis.asyncio import Redis

from agent_stm.application.interfaces.observability import (
    RepositoryOperationObserver,
)
from agent_stm.bootstrap import STMBackendRuntime, STMFactory
from agent_stm.configuration import BaseSTMBackendConfig
from agent_stm.infrastructure.observability import (
    LoggingRepositoryOperationObserver,
)

from .health import RedisHealthCheck
from .redis_memory_repository import RedisMemoryRepository
from .settings import RedisSTMBackendConfig


def register_redis_backend(factory: STMFactory) -> None:
    """Enable Redis on one explicitly supplied STM factory."""

    factory.register(
        provider="redis",
        config_class=RedisSTMBackendConfig,
        creator_func=create_redis_backend,
    )


async def create_redis_backend(
    config: BaseSTMBackendConfig,
    observer: RepositoryOperationObserver | None,
) -> STMBackendRuntime:
    """Create all runtime objects owned by the Redis backend."""

    if not isinstance(config, RedisSTMBackendConfig):
        raise TypeError(
            "redis requires RedisSTMBackendConfig, "
            f"got {type(config).__name__}"
        )

    redis = create_redis_client(config)
    try:
        repository = build_redis_repository(config, redis, observer=observer)
        health_check = RedisHealthCheck(
            redis,
            key_prefix=config.repository.key_prefix,
        )
    except Exception:
        await redis.aclose()
        raise

    return STMBackendRuntime(
        repository=repository,
        health_check=health_check,
        shutdown_hooks=(redis.aclose,),
    )


def create_redis_client(config: RedisSTMBackendConfig) -> Redis:
    """Create the Redis connection pool from backend-owned settings."""

    return Redis(**config.connection.client_options())


def build_redis_repository(
    config: RedisSTMBackendConfig,
    redis: Redis,
    *,
    observer: RepositoryOperationObserver | None = None,
) -> RedisMemoryRepository:
    """Build the Redis adapter behind the backend-neutral repository port."""

    effective_observer = (
        observer
        if observer is not None
        else LoggingRepositoryOperationObserver()
    )
    return RedisMemoryRepository(
        redis,
        config.repository,
        observer=effective_observer,
    )
