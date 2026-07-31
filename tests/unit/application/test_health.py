"""Tests for readiness aggregation and container lifecycle."""

import unittest
from unittest.mock import AsyncMock

from agent_stm.application.health import (
    HealthCheckResult,
    HealthService,
)
from agent_stm.bootstrap.container import ApplicationContainer


class StaticHealthCheck:
    def __init__(self, result: HealthCheckResult) -> None:
        self._result = result

    async def check(self) -> HealthCheckResult:
        return self._result


class HealthServiceTests(unittest.IsolatedAsyncioTestCase):
    async def test_readiness_requires_every_check_to_be_healthy(self) -> None:
        service = HealthService(
            (
                StaticHealthCheck(HealthCheckResult("redis", True, 0.01)),
                StaticHealthCheck(HealthCheckResult("other", False, 0.02, "down")),
            )
        )

        report = await service.readiness()

        self.assertFalse(report.ready)
        self.assertEqual(len(report.checks), 2)

    async def test_empty_health_service_is_not_ready(self) -> None:
        report = await HealthService(()).readiness()

        self.assertFalse(report.ready)


class ApplicationContainerTests(unittest.IsolatedAsyncioTestCase):
    async def test_container_owns_and_closes_resources_once(self) -> None:
        resource = AsyncMock()
        service = HealthService(
            (StaticHealthCheck(HealthCheckResult("redis", True, 0.01)),)
        )
        container = ApplicationContainer(
            memory_manager=AsyncMock(),
            health_service=service,
            resources=(resource,),
        )

        self.assertTrue((await container.readiness()).ready)
        await container.close()
        await container.close()

        resource.aclose.assert_awaited_once()
        with self.assertRaisesRegex(RuntimeError, "closed"):
            await container.readiness()

    async def test_close_attempts_every_resource_when_one_fails(self) -> None:
        first = AsyncMock()
        second = AsyncMock()
        second.aclose.side_effect = RuntimeError("close failed")
        container = ApplicationContainer(
            memory_manager=AsyncMock(),
            health_service=HealthService(()),
            resources=(first, second),
        )

        with self.assertRaises(ExceptionGroup):
            await container.close()

        first.aclose.assert_awaited_once()
        second.aclose.assert_awaited_once()
