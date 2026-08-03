"""Tests for the Redis readiness adapter."""

import unittest
from unittest.mock import AsyncMock

from redis.exceptions import ConnectionError

from agent_stm.infrastructure.redis.health import RedisHealthCheck


class RedisHealthCheckTests(unittest.IsolatedAsyncioTestCase):
    async def test_healthy_ping(self) -> None:
        redis = AsyncMock()
        redis.ping.return_value = True
        redis.set.return_value = True
        probe_value: bytes | None = None

        async def remember_probe(
            key: str,
            value: bytes,
            **kwargs: object,
        ) -> bool:
            nonlocal probe_value
            del key, kwargs
            probe_value = value
            return True

        async def return_probe(*args: object, **kwargs: object) -> bytes | None:
            del args, kwargs
            return probe_value

        redis.set.side_effect = remember_probe
        redis.get.side_effect = return_probe
        redis.eval.side_effect = return_probe
        redis.delete.return_value = 1

        result = await RedisHealthCheck(redis).check()

        self.assertTrue(result.healthy)
        self.assertEqual(result.name, "redis")
        self.assertIsNone(result.detail)
        redis.set.assert_awaited_once()
        redis.get.assert_awaited_once()
        redis.eval.assert_awaited_once()
        redis.delete.assert_awaited_once()

    async def test_redis_error_becomes_unhealthy_result(self) -> None:
        redis = AsyncMock()
        redis.ping.side_effect = ConnectionError("secret endpoint")

        result = await RedisHealthCheck(redis).check()

        self.assertFalse(result.healthy)
        self.assertEqual(result.detail, "ConnectionError")
        self.assertNotIn("secret endpoint", repr(result))

    async def test_missing_eval_permission_is_unhealthy_and_cleans_up(self) -> None:
        redis = AsyncMock()
        redis.ping.return_value = True
        probe_value: bytes | None = None

        async def remember_probe(
            key: str,
            value: bytes,
            **kwargs: object,
        ) -> bool:
            nonlocal probe_value
            del key, kwargs
            probe_value = value
            return True

        redis.set.side_effect = remember_probe
        redis.get.side_effect = lambda _: probe_value
        redis.eval.side_effect = ConnectionError("permission denied")
        redis.delete.return_value = 1

        result = await RedisHealthCheck(redis).check()

        self.assertFalse(result.healthy)
        self.assertEqual(result.detail, "ConnectionError")
        redis.delete.assert_awaited_once()
