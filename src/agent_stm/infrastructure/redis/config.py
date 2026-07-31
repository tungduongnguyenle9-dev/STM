"""Redis adapter policy.

Connection settings live in :mod:`agent_stm.configuration`; this module only
contains policy needed by the repository implementation itself.
"""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class RedisRepositorySettings:
    """Immutable Redis key namespace, expiration, and read retry policy."""

    key_prefix: str
    ttl_seconds: int
    read_retry_attempts: int = 3
    retry_base_delay_seconds: float = 0.05

    def __post_init__(self) -> None:
        if not isinstance(self.key_prefix, str):
            raise TypeError("key_prefix must be a string")
        if not self.key_prefix.strip():
            raise ValueError("key_prefix must be non-empty")

        if not isinstance(self.ttl_seconds, int) or isinstance(
            self.ttl_seconds,
            bool,
        ):
            raise TypeError("ttl_seconds must be an integer")
        if self.ttl_seconds <= 0:
            raise ValueError("ttl_seconds must be greater than zero")

        if not isinstance(self.read_retry_attempts, int) or isinstance(
            self.read_retry_attempts,
            bool,
        ):
            raise TypeError("read_retry_attempts must be an integer")
        if self.read_retry_attempts <= 0:
            raise ValueError("read_retry_attempts must be greater than zero")

        if not isinstance(
            self.retry_base_delay_seconds,
            (int, float),
        ) or isinstance(self.retry_base_delay_seconds, bool):
            raise TypeError("retry_base_delay_seconds must be a number")
        if self.retry_base_delay_seconds <= 0:
            raise ValueError("retry_base_delay_seconds must be greater than zero")


# Backwards-compatible alias for callers using the first public adapter config.
RedisConfig = RedisRepositorySettings
