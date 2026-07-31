"""Construct the STM application and all concrete infrastructure."""

from redis.asyncio import Redis

from agent_stm.application.health import HealthService
from agent_stm.application.interfaces.observability import (
    RepositoryOperationObserver,
)
from agent_stm.application.memory_manager import MemoryManager
from agent_stm.configuration.models import ApplicationSettings
from agent_stm.infrastructure.observability import (
    LoggingRepositoryOperationObserver,
)
from agent_stm.infrastructure.redis.config import RedisRepositorySettings
from agent_stm.infrastructure.redis.health import RedisHealthCheck
from agent_stm.infrastructure.redis.redis_memory_repository import (
    RedisMemoryRepository,
)

from .container import ApplicationContainer


def build_application(
    settings: ApplicationSettings,
    *,
    observer: RepositoryOperationObserver | None = None,
) -> ApplicationContainer:
    """Build one container from a validated immutable settings snapshot."""

    redis = create_redis_client(settings)
    repository = build_redis_repository(
        settings,
        redis,
        observer=observer,
    )
    return ApplicationContainer(
        memory_manager=MemoryManager(repository),
        health_service=HealthService((RedisHealthCheck(redis),)),
        resources=(redis,),
    )


def create_redis_client(settings: ApplicationSettings) -> Redis:
    """Create the owned Redis connection pool from typed settings."""

    client_options = settings.redis.client_options()
    if settings.redis.url:
        return Redis.from_url(settings.redis.url, **client_options)
    return Redis(**client_options)


def build_redis_repository(
    settings: ApplicationSettings,
    redis: Redis,
    *,
    observer: RepositoryOperationObserver | None = None,
) -> RedisMemoryRepository:
    """Wire the Redis adapter from application settings."""

    return RedisMemoryRepository(
        redis,
        RedisRepositorySettings(
            key_prefix=settings.stm.key_prefix,
            ttl_seconds=settings.stm.ttl_seconds,
            read_retry_attempts=settings.stm.read_retry_attempts,
            retry_base_delay_seconds=(settings.stm.retry_base_delay_seconds),
        ),
        observer=observer or LoggingRepositoryOperationObserver(),
    )
