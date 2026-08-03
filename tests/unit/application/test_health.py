"""Tests for STM component health export and container lifecycle."""

import unittest
from unittest.mock import AsyncMock

from agent_stm.application.health import (
    HealthCheckResult,
    STMHealthCheck,
)
from agent_stm.bootstrap.container import STMContainer


class StaticHealthCheck:
    def __init__(self, result: HealthCheckResult) -> None:
        self._result = result

    async def check(self) -> HealthCheckResult:
        return self._result


class RaisingHealthCheck:
    async def check(self) -> HealthCheckResult:
        raise RuntimeError("credential must not leak")


class STMHealthCheckTests(unittest.IsolatedAsyncioTestCase):
    async def test_exports_one_healthy_stm_result(self) -> None:
        check = STMHealthCheck(
            StaticHealthCheck(HealthCheckResult("redis", True, 0.01))
        )

        result = await check.check()

        self.assertEqual(result.name, "stm")
        self.assertTrue(result.healthy)
        self.assertIsNone(result.detail)

    async def test_dependency_failure_is_scoped_to_stm(self) -> None:
        check = STMHealthCheck(
            StaticHealthCheck(
                HealthCheckResult("redis", False, 0.02, "ConnectionError")
            )
        )

        result = await check.check()

        self.assertEqual(result.name, "stm")
        self.assertFalse(result.healthy)
        self.assertEqual(result.detail, "redis: ConnectionError")

    async def test_unexpected_dependency_error_is_credential_safe(self) -> None:
        result = await STMHealthCheck(RaisingHealthCheck()).check()

        self.assertFalse(result.healthy)
        self.assertEqual(result.detail, "DependencyCheckRuntimeError")
        self.assertNotIn("credential", repr(result))


class STMContainerTests(unittest.IsolatedAsyncioTestCase):
    async def test_container_runs_shutdown_hooks_once(self) -> None:
        shutdown = AsyncMock()
        health_check = StaticHealthCheck(HealthCheckResult("stm", True, 0.01))
        container = STMContainer(
            memory_manager=AsyncMock(),
            health_check=health_check,
            shutdown_hooks=(shutdown,),
        )

        self.assertIs(container.health_check, health_check)
        self.assertTrue((await container.health_check.check()).healthy)
        await container.close()
        await container.close()

        shutdown.assert_awaited_once()
        with self.assertRaisesRegex(RuntimeError, "closed"):
            _ = container.health_check

    async def test_close_attempts_every_hook_when_one_fails(self) -> None:
        first = AsyncMock()
        second = AsyncMock()
        second.side_effect = RuntimeError("close failed")
        container = STMContainer(
            memory_manager=AsyncMock(),
            health_check=StaticHealthCheck(
                HealthCheckResult("stm", False, 0.0, "not configured")
            ),
            shutdown_hooks=(first, second),
        )

        with self.assertRaises(ExceptionGroup):
            await container.close()

        first.assert_awaited_once()
        second.assert_awaited_once()

    async def test_failed_shutdown_hook_can_be_retried(self) -> None:
        shutdown = AsyncMock()
        shutdown.side_effect = [RuntimeError("temporary"), None]
        container = STMContainer(
            memory_manager=AsyncMock(),
            health_check=StaticHealthCheck(
                HealthCheckResult("stm", False, 0.0, "not configured")
            ),
            shutdown_hooks=(shutdown,),
        )

        with self.assertRaises(ExceptionGroup):
            await container.close()
        with self.assertRaisesRegex(RuntimeError, "closed"):
            _ = container.health_check

        await container.close()
        await container.close()

        self.assertEqual(shutdown.await_count, 2)
