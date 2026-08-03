"""Standalone environment loader for the Redis STM backend."""

import os
from collections.abc import Mapping
from typing import cast

from .settings import (
    DeploymentEnvironment,
    RedisConnectionSettings,
    RedisRepositorySettings,
    RedisSTMBackendConfig,
)


class EnvironmentRedisSTMBackendConfigLoader:
    """Build a Redis backend config from environment variables.

    A complete Agent Platform may load configuration by another mechanism and
    construct ``RedisSTMBackendConfig`` directly.
    """

    def __init__(self, environment: Mapping[str, str] | None = None) -> None:
        self._environment = environment

    def load(self) -> RedisSTMBackendConfig:
        environment = os.environ if self._environment is None else self._environment
        deployment_environment = _deployment_environment(environment)
        connection = RedisConnectionSettings(
            host=_required(environment, "REDIS_HOST"),
            port=_positive_int(environment, "REDIS_PORT"),
            username=_optional(environment, "REDIS_USERNAME", default="default"),
            password=_optional(environment, "REDIS_PASSWORD"),
            ssl=_boolean(environment, "REDIS_SSL", default=True),
            connect_timeout_seconds=_positive_float(
                environment, "REDIS_CONNECT_TIMEOUT_SECONDS", default=10.0
            ),
            socket_timeout_seconds=_positive_float(
                environment, "REDIS_SOCKET_TIMEOUT_SECONDS", default=10.0
            ),
            health_check_interval_seconds=_positive_int(
                environment, "REDIS_HEALTH_CHECK_INTERVAL_SECONDS", default=30
            ),
            max_connections=_positive_int(
                environment, "REDIS_MAX_CONNECTIONS", default=20
            ),
        )

        return RedisSTMBackendConfig(
            environment=deployment_environment,
            connection=connection,
            repository=RedisRepositorySettings(
                key_prefix=_optional(
                    environment,
                    "REDIS_KEY_PREFIX",
                    default=f"agent-stm:{deployment_environment}:stm:",
                )
                or f"agent-stm:{deployment_environment}:stm:",
                ttl_seconds=_positive_int(
                    environment, "REDIS_TTL_SECONDS", default=3600
                ),
                max_payload_bytes=_positive_int(
                    environment, "STM_MAX_PAYLOAD_BYTES", default=262_144
                ),
                read_retry_attempts=_positive_int(
                    environment, "REDIS_READ_RETRY_ATTEMPTS", default=3
                ),
                retry_base_delay_seconds=_positive_float(
                    environment, "REDIS_RETRY_BASE_DELAY_SECONDS", default=0.05
                ),
                retry_max_delay_seconds=_positive_float(
                    environment, "REDIS_RETRY_MAX_DELAY_SECONDS", default=1.0
                ),
            ),
        )


def _deployment_environment(
    environment: Mapping[str, str],
) -> DeploymentEnvironment:
    value = (_optional(environment, "APP_ENV", default="development") or "").lower()
    allowed = {"development", "test", "staging", "production"}
    if value not in allowed:
        raise ValueError("APP_ENV must be development, test, staging, or production")
    return cast(DeploymentEnvironment, value)


def _optional(
    environment: Mapping[str, str],
    name: str,
    *,
    default: str | None = None,
) -> str | None:
    value = environment.get(name)
    if value is None:
        return default
    normalized = value.strip()
    return normalized or default


def _required(environment: Mapping[str, str], name: str) -> str:
    value = _optional(environment, name)
    if value is None:
        raise ValueError(f"Missing required environment variable {name}")
    return value


def _positive_int(
    environment: Mapping[str, str],
    name: str,
    *,
    default: int | None = None,
) -> int:
    raw_value = environment.get(name)
    if raw_value is None:
        if default is None:
            raise ValueError(f"Missing required environment variable {name}")
        return default
    try:
        value = int(raw_value)
    except ValueError as error:
        raise ValueError(f"{name} must be an integer") from error
    if value <= 0:
        raise ValueError(f"{name} must be greater than zero")
    return value


def _positive_float(
    environment: Mapping[str, str],
    name: str,
    *,
    default: float,
) -> float:
    raw_value = environment.get(name)
    if raw_value is None:
        return default
    try:
        value = float(raw_value)
    except ValueError as error:
        raise ValueError(f"{name} must be a number") from error
    if value <= 0:
        raise ValueError(f"{name} must be greater than zero")
    return value


def _boolean(
    environment: Mapping[str, str],
    name: str,
    *,
    default: bool,
) -> bool:
    raw_value = environment.get(name)
    if raw_value is None:
        return default
    normalized = raw_value.strip().lower()
    if normalized in {"1", "true", "yes", "on"}:
        return True
    if normalized in {"0", "false", "no", "off"}:
        return False
    raise ValueError(f"{name} must be true or false")
