"""Tests for the Redis readiness adapter."""

import unittest
from unittest.mock import AsyncMock

from redis.exceptions import ConnectionError

from agent_stm.infrastructure.redis.health import RedisHealthCheck


class RedisHealthCheckTests(unittest.IsolatedAsyncioTestCase):
    async def test_healthy_ping(self) -> None:
        redis = AsyncMock()
        redis.ping.return_value = True

        result = await RedisHealthCheck(redis).check()

        self.assertTrue(result.healthy)
        self.assertEqual(result.name, "redis")
        self.assertIsNone(result.detail)

    async def test_redis_error_becomes_unhealthy_result(self) -> None:
        redis = AsyncMock()
        redis.ping.side_effect = ConnectionError("secret endpoint")

        result = await RedisHealthCheck(redis).check()

        self.assertFalse(result.healthy)
        self.assertEqual(result.detail, "ConnectionError")
        self.assertNotIn("secret endpoint", repr(result))
