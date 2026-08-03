"""Verify Redis connectivity and the complete STM application lifecycle."""

from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path
from uuid import uuid4

from redis.exceptions import AuthenticationError, ConnectionError, RedisError

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SOURCE_ROOT = PROJECT_ROOT / "src"
if str(SOURCE_ROOT) not in sys.path:
    sys.path.insert(0, str(SOURCE_ROOT))

from agent_stm import STMFactory  # noqa: E402
from agent_stm.domain.exceptions import STMError  # noqa: E402
from agent_stm.infrastructure.redis import (  # noqa: E402
    EnvironmentRedisSTMBackendConfigLoader,
    register_redis_backend,
)


async def verify() -> None:
    """Check readiness and exercise initialize, load, and delete."""

    config = EnvironmentRedisSTMBackendConfigLoader().load()
    if config.environment == "production" and os.getenv(
        "ALLOW_PRODUCTION_REDIS_CHECK",
        "",
    ).strip().lower() not in {"1", "true", "yes", "on"}:
        raise RuntimeError(
            "Refusing to mutate production Redis without "
            "ALLOW_PRODUCTION_REDIS_CHECK=true"
        )
    factory = STMFactory()
    register_redis_backend(factory)
    container = await factory.create(config)
    manager = container.memory_manager
    session_id = f"cloud-check-{uuid4()}"
    session_created = False

    async with container:
        health = await container.health_check.check()
        if not health.healthy:
            detail = health.detail
            if detail == "redis: AuthenticationError":
                raise AuthenticationError
            raise ConnectionError(f"STM readiness failed ({detail})")
        latency_ms = health.latency_seconds * 1000
        print(f"STM readiness succeeded ({latency_ms:.1f} ms)")

        try:
            created = await manager.initialize(session_id)
            session_created = True
            loaded = await manager.load(session_id)
            if loaded != created:
                raise RuntimeError("Loaded STM does not match created STM")
            print(
                "STM lifecycle succeeded: "
                f"initialize(revision={created.revision}, "
                f"schema={created.schema_version}) -> load"
            )

            await manager.delete(session_id)
            session_created = False
            print("Cleanup succeeded: temporary STM session deleted")
        finally:
            if session_created:
                await manager.delete(session_id)


def main() -> int:
    """Run verification with concise, credential-safe errors."""

    try:
        asyncio.run(verify())
    except AuthenticationError:
        print(
            "Authentication failed. Use the Redis database user password, "
            "not a Redis Cloud management API key.",
            file=sys.stderr,
        )
        return 1
    except ConnectionError as error:
        print(
            f"Connection failed: {error}. Check REDIS_HOST, REDIS_PORT, "
            "database status, credentials, and REDIS_SSL.",
            file=sys.stderr,
        )
        return 1
    except (RedisError, STMError, ValueError, RuntimeError) as error:
        print(f"Redis Cloud check failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
