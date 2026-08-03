"""Tests for opt-in Redis backend registration and composition."""

import unittest

from agent_stm import STMFactory
from agent_stm.infrastructure.redis import (
    RedisConnectionSettings,
    RedisSTMBackendConfig,
    register_redis_backend,
)


class RedisBackendTests(unittest.IsolatedAsyncioTestCase):
    async def test_registered_backend_builds_without_eager_connection(self) -> None:
        factory = STMFactory()
        register_redis_backend(factory)
        config = RedisSTMBackendConfig(
            connection=RedisConnectionSettings(
                host="localhost",
                port=6379,
                ssl=False,
            ),
            environment="test",
        )

        container = await factory.create(config)

        self.assertIsNotNone(container.memory_manager)
        await container.close()

    def test_redis_registration_is_explicit_per_factory(self) -> None:
        first = STMFactory()
        second = STMFactory()
        register_redis_backend(first)
        register_redis_backend(second)

        with self.assertRaisesRegex(ValueError, "already registered"):
            register_redis_backend(first)
