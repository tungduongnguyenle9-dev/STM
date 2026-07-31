"""Environment-backed settings provider."""

import os
from collections.abc import Mapping

from .models import (
    ApplicationSettings,
    RedisConnectionSettings,
    ShortTermMemorySettings,
)


class EnvironmentSettingsProvider:
    """Build typed settings from process environment variables."""

    def __init__(self, environment: Mapping[str, str] | None = None) -> None:
        self._environment = environment

    def load(self) -> ApplicationSettings:
        environment = os.environ if self._environment is None else self._environment
        redis_url = _optional(environment, "STM_REDIS_URL")

        if redis_url:
            redis = RedisConnectionSettings(
                url=redis_url,
                connect_timeout_seconds=_positive_float(
                    environment,
                    "REDIS_CONNECT_TIMEOUT_SECONDS",
                    default=10.0,
                ),
                socket_timeout_seconds=_positive_float(
                    environment,
                    "REDIS_SOCKET_TIMEOUT_SECONDS",
                    default=10.0,
                ),
                health_check_interval_seconds=_positive_int(
                    environment,
                    "REDIS_HEALTH_CHECK_INTERVAL_SECONDS",
                    default=30,
                ),
                max_connections=_positive_int(
                    environment,
                    "REDIS_MAX_CONNECTIONS",
                    default=20,
                ),
            )
        else:
            redis = RedisConnectionSettings(
                host=_required(environment, "REDIS_HOST"),
                port=_positive_int(environment, "REDIS_PORT"),
                username=_optional(
                    environment,
                    "REDIS_USERNAME",
                    default="default",
                ),
                password=_optional(environment, "REDIS_PASSWORD"),
                ssl=_boolean(environment, "REDIS_SSL", default=False),
                connect_timeout_seconds=_positive_float(
                    environment,
                    "REDIS_CONNECT_TIMEOUT_SECONDS",
                    default=10.0,
                ),
                socket_timeout_seconds=_positive_float(
                    environment,
                    "REDIS_SOCKET_TIMEOUT_SECONDS",
                    default=10.0,
                ),
                health_check_interval_seconds=_positive_int(
                    environment,
                    "REDIS_HEALTH_CHECK_INTERVAL_SECONDS",
                    default=30,
                ),
                max_connections=_positive_int(
                    environment,
                    "REDIS_MAX_CONNECTIONS",
                    default=20,
                ),
            )

        return ApplicationSettings(
            redis=redis,
            stm=ShortTermMemorySettings(
                key_prefix=_optional(
                    environment,
                    "REDIS_KEY_PREFIX",
                    default="agent:stm:",
                )
                or "agent:stm:",
                ttl_seconds=_positive_int(
                    environment,
                    "REDIS_TTL_SECONDS",
                    default=3600,
                ),
                read_retry_attempts=_positive_int(
                    environment,
                    "REDIS_READ_RETRY_ATTEMPTS",
                    default=3,
                ),
                retry_base_delay_seconds=_positive_float(
                    environment,
                    "REDIS_RETRY_BASE_DELAY_SECONDS",
                    default=0.05,
                ),
            ),
        )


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
