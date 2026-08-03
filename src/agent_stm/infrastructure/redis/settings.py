"""Validated settings owned by the Redis STM backend."""

from dataclasses import dataclass, field
from typing import Any, Literal, TypeAlias

from agent_stm.configuration import BaseSTMBackendConfig

DeploymentEnvironment: TypeAlias = Literal[
    "development",
    "test",
    "staging",
    "production",
]


def _bounded_integer(
    value: int,
    *,
    name: str,
    minimum: int = 1,
    maximum: int,
) -> None:
    if not isinstance(value, int) or isinstance(value, bool):
        raise TypeError(f"{name} must be an integer")
    if not minimum <= value <= maximum:
        raise ValueError(f"{name} must be between {minimum} and {maximum}")


def _bounded_number(
    value: float,
    *,
    name: str,
    minimum: float,
    maximum: float,
) -> None:
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        raise TypeError(f"{name} must be a number")
    if not minimum <= value <= maximum:
        raise ValueError(f"{name} must be between {minimum} and {maximum}")


@dataclass(frozen=True, slots=True)
class RedisConnectionSettings:
    """Connection-pool settings for one Redis deployment."""

    host: str
    port: int
    username: str | None = "default"
    password: str | None = field(default=None, repr=False)
    ssl: bool = True
    connect_timeout_seconds: float = 10.0
    socket_timeout_seconds: float = 10.0
    health_check_interval_seconds: int = 30
    max_connections: int = 20

    def __post_init__(self) -> None:
        if not isinstance(self.host, str) or not self.host.strip():
            raise ValueError("host must be a non-empty hostname")
        if any(
            marker in self.host for marker in ("://", "@", ":", " ", "\t", "\n")
        ):
            raise ValueError(
                "host must contain only a hostname without scheme, "
                "credentials, port, or whitespace"
            )
        _bounded_integer(self.port, name="port", maximum=65_535)

        if not isinstance(self.ssl, bool):
            raise TypeError("ssl must be a boolean")
        _bounded_number(
            self.connect_timeout_seconds,
            name="connect_timeout_seconds",
            minimum=0.1,
            maximum=60.0,
        )
        _bounded_number(
            self.socket_timeout_seconds,
            name="socket_timeout_seconds",
            minimum=0.1,
            maximum=60.0,
        )
        _bounded_integer(
            self.health_check_interval_seconds,
            name="health_check_interval_seconds",
            maximum=300,
        )
        _bounded_integer(
            self.max_connections,
            name="max_connections",
            maximum=1_000,
        )

    @property
    def uses_tls(self) -> bool:
        """Return whether transport encryption is enabled."""

        return self.ssl

    def client_options(self) -> dict[str, Any]:
        """Return connection options accepted by redis-py."""

        return {
            "decode_responses": False,
            "socket_connect_timeout": self.connect_timeout_seconds,
            "socket_timeout": self.socket_timeout_seconds,
            "health_check_interval": self.health_check_interval_seconds,
            "max_connections": self.max_connections,
            "host": self.host,
            "port": self.port,
            "username": self.username,
            "password": self.password,
            "ssl": self.ssl,
        }


@dataclass(frozen=True, slots=True)
class RedisRepositorySettings:
    """Redis persistence policy for bounded STM aggregates."""

    key_prefix: str = "agent-stm:development:stm:"
    ttl_seconds: int = 3_600
    max_payload_bytes: int = 262_144
    read_retry_attempts: int = 3
    retry_base_delay_seconds: float = 0.05
    retry_max_delay_seconds: float = 1.0

    def __post_init__(self) -> None:
        if not isinstance(self.key_prefix, str):
            raise TypeError("key_prefix must be a string")
        if not self.key_prefix.strip():
            raise ValueError("key_prefix must be non-empty")
        if len(self.key_prefix) > 200:
            raise ValueError("key_prefix must be at most 200 characters")
        if any(character.isspace() for character in self.key_prefix):
            raise ValueError("key_prefix must not contain whitespace")

        _bounded_integer(self.ttl_seconds, name="ttl_seconds", maximum=604_800)
        _bounded_integer(
            self.max_payload_bytes,
            name="max_payload_bytes",
            minimum=4_096,
            maximum=1_048_576,
        )
        _bounded_integer(
            self.read_retry_attempts,
            name="read_retry_attempts",
            maximum=5,
        )
        _bounded_number(
            self.retry_base_delay_seconds,
            name="retry_base_delay_seconds",
            minimum=0.001,
            maximum=2.0,
        )
        _bounded_number(
            self.retry_max_delay_seconds,
            name="retry_max_delay_seconds",
            minimum=0.001,
            maximum=30.0,
        )
        if self.retry_base_delay_seconds > self.retry_max_delay_seconds:
            raise ValueError(
                "retry_base_delay_seconds must not exceed retry_max_delay_seconds"
            )


@dataclass(frozen=True, slots=True)
class RedisSTMBackendConfig(BaseSTMBackendConfig):
    """Complete configuration accepted by the Redis backend creator."""

    connection: RedisConnectionSettings
    repository: RedisRepositorySettings = field(default_factory=RedisRepositorySettings)
    environment: DeploymentEnvironment = "development"

    @property
    def provider(self) -> str:
        """Return the provider key used by ``STMFactory``."""

        return "redis"

    def __post_init__(self) -> None:
        allowed = {"development", "test", "staging", "production"}
        if self.environment not in allowed:
            raise ValueError(
                "environment must be development, test, staging, or production"
            )
        if self.environment in {"staging", "production"} and not (
            self.connection.uses_tls
        ):
            raise ValueError(
                "TLS is required for Redis in staging and production environments"
            )
