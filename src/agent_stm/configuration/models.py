"""Immutable, validated runtime settings."""

from dataclasses import dataclass, field
from typing import Any


def _positive_integer(value: int, *, name: str) -> None:
    if not isinstance(value, int) or isinstance(value, bool):
        raise TypeError(f"{name} must be an integer")
    if value <= 0:
        raise ValueError(f"{name} must be greater than zero")


def _positive_number(value: float, *, name: str) -> None:
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        raise TypeError(f"{name} must be a number")
    if value <= 0:
        raise ValueError(f"{name} must be greater than zero")


@dataclass(frozen=True, slots=True)
class RedisConnectionSettings:
    """Connection-pool settings for one Redis deployment."""

    host: str | None = None
    port: int | None = None
    username: str | None = "default"
    password: str | None = field(default=None, repr=False)
    ssl: bool = False
    url: str | None = field(default=None, repr=False)
    connect_timeout_seconds: float = 10.0
    socket_timeout_seconds: float = 10.0
    health_check_interval_seconds: int = 30
    max_connections: int = 20

    def __post_init__(self) -> None:
        if self.url:
            if not isinstance(self.url, str):
                raise TypeError("url must be a string")
        else:
            if not isinstance(self.host, str) or not self.host.strip():
                raise ValueError("host is required when url is not configured")
            if any(
                marker in self.host for marker in ("://", "@", ":", " ", "\t", "\n")
            ):
                raise ValueError(
                    "host must contain only a hostname without scheme, "
                    "credentials, port, or whitespace"
                )
            if self.port is None:
                raise ValueError("port is required when url is not configured")
            _positive_integer(self.port, name="port")
            if self.port > 65535:
                raise ValueError("port must be at most 65535")

        if not isinstance(self.ssl, bool):
            raise TypeError("ssl must be a boolean")
        _positive_number(
            self.connect_timeout_seconds,
            name="connect_timeout_seconds",
        )
        _positive_number(
            self.socket_timeout_seconds,
            name="socket_timeout_seconds",
        )
        _positive_integer(
            self.health_check_interval_seconds,
            name="health_check_interval_seconds",
        )
        _positive_integer(self.max_connections, name="max_connections")

    def client_options(self) -> dict[str, Any]:
        """Return connection options accepted by redis-py."""

        options: dict[str, Any] = {
            "decode_responses": False,
            "socket_connect_timeout": self.connect_timeout_seconds,
            "socket_timeout": self.socket_timeout_seconds,
            "health_check_interval": self.health_check_interval_seconds,
            "max_connections": self.max_connections,
        }
        if self.url:
            return options

        options.update(
            {
                "host": self.host,
                "port": self.port,
                "username": self.username,
                "password": self.password,
                "ssl": self.ssl,
            }
        )
        return options


@dataclass(frozen=True, slots=True)
class ShortTermMemorySettings:
    """STM policy mapped to the active persistence adapter at bootstrap."""

    key_prefix: str = "agent:stm:"
    ttl_seconds: int = 3600
    read_retry_attempts: int = 3
    retry_base_delay_seconds: float = 0.05

    def __post_init__(self) -> None:
        if not isinstance(self.key_prefix, str):
            raise TypeError("key_prefix must be a string")
        if not self.key_prefix.strip():
            raise ValueError("key_prefix must be non-empty")
        _positive_integer(self.ttl_seconds, name="ttl_seconds")
        _positive_integer(
            self.read_retry_attempts,
            name="read_retry_attempts",
        )
        _positive_number(
            self.retry_base_delay_seconds,
            name="retry_base_delay_seconds",
        )


@dataclass(frozen=True, slots=True)
class ApplicationSettings:
    """Complete validated settings snapshot used by the composition root."""

    redis: RedisConnectionSettings
    stm: ShortTermMemorySettings = field(default_factory=ShortTermMemorySettings)
