"""Redis persistence adapter and opt-in STM backend plugin."""

from .backend import (
    build_redis_repository,
    create_redis_backend,
    create_redis_client,
    register_redis_backend,
)
from .environment import EnvironmentRedisSTMBackendConfigLoader
from .health import RedisHealthCheck
from .redis_memory_repository import RedisMemoryRepository
from .settings import (
    DeploymentEnvironment,
    RedisConnectionSettings,
    RedisRepositorySettings,
    RedisSTMBackendConfig,
)

__all__ = [
    "DeploymentEnvironment",
    "EnvironmentRedisSTMBackendConfigLoader",
    "RedisConnectionSettings",
    "RedisHealthCheck",
    "RedisMemoryRepository",
    "RedisRepositorySettings",
    "RedisSTMBackendConfig",
    "build_redis_repository",
    "create_redis_backend",
    "create_redis_client",
    "register_redis_backend",
]
