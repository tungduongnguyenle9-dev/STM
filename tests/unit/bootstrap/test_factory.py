"""Tests for the backend-neutral STM factory registry."""

import unittest
from unittest.mock import AsyncMock

from agent_stm.application.health import HealthCheckResult
from agent_stm.bootstrap import STMBackendRuntime, STMFactory
from agent_stm.configuration import BaseSTMBackendConfig


class FakeBackendConfig(BaseSTMBackendConfig):
    @property
    def provider(self) -> str:
        return "fake"


class OtherFakeBackendConfig(BaseSTMBackendConfig):
    @property
    def provider(self) -> str:
        return "fake"


class FakeHealthCheck:
    async def check(self) -> HealthCheckResult:
        return HealthCheckResult("fake", True, 0.0)


class STMFactoryTests(unittest.IsolatedAsyncioTestCase):
    async def test_registered_creator_builds_backend_neutral_container(self) -> None:
        shutdown = AsyncMock()
        repository = AsyncMock()
        creator = AsyncMock(
            return_value=STMBackendRuntime(
                repository=repository,
                health_check=FakeHealthCheck(),
                shutdown_hooks=(shutdown,),
            )
        )
        factory = STMFactory()
        factory.register(
            provider="fake",
            config_class=FakeBackendConfig,
            creator_func=creator,
        )
        config = FakeBackendConfig()

        container = await factory.create(config)

        creator.assert_awaited_once_with(config, None)
        health = await container.health_check.check()
        self.assertEqual(health.name, "stm")
        self.assertTrue(health.healthy)
        await container.close()
        shutdown.assert_awaited_once()

    def test_duplicate_provider_is_rejected(self) -> None:
        factory = STMFactory()
        creator = AsyncMock()
        factory.register(
            provider="fake",
            config_class=FakeBackendConfig,
            creator_func=creator,
        )

        with self.assertRaisesRegex(ValueError, "already registered"):
            factory.register(
                provider="fake",
                config_class=FakeBackendConfig,
                creator_func=creator,
            )

    def test_empty_provider_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "non-empty"):
            STMFactory().register(
                provider="  ",
                config_class=FakeBackendConfig,
                creator_func=AsyncMock(),
            )

    async def test_unsupported_provider_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "Unsupported"):
            await STMFactory().create(FakeBackendConfig())

    async def test_registered_provider_validates_its_config_class(self) -> None:
        factory = STMFactory()
        factory.register(
            provider="fake",
            config_class=FakeBackendConfig,
            creator_func=AsyncMock(),
        )

        with self.assertRaisesRegex(TypeError, "requires FakeBackendConfig"):
            await factory.create(OtherFakeBackendConfig())

    async def test_plain_object_config_is_rejected(self) -> None:
        with self.assertRaisesRegex(TypeError, "BaseSTMBackendConfig"):
            await STMFactory().create(object())  # type: ignore[arg-type]
