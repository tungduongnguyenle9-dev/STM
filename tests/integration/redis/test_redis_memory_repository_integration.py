"""Repository contract tests against a real disposable Redis namespace."""

import os
import unittest
from dataclasses import replace
from uuid import uuid4

from agent_stm.domain.exceptions import MemoryPersistenceError
from agent_stm.infrastructure.redis import (
    EnvironmentRedisSTMBackendConfigLoader,
    build_redis_repository,
    create_redis_client,
)
from tests.contracts.memory_repository_contract import (
    MemoryRepositoryContract,
)
from tests.helpers import make_memory

RUN_INTEGRATION_TESTS = (
    os.getenv("RUN_REDIS_INTEGRATION_TESTS", "").strip().lower()
    in {"1", "true", "yes", "on"}
    and os.getenv("APP_ENV", "").strip().lower() == "test"
)


@unittest.skipUnless(
    RUN_INTEGRATION_TESTS,
    "Set RUN_REDIS_INTEGRATION_TESTS=true and APP_ENV=test to run tests "
    "against a dedicated disposable Redis database",
)
class RedisMemoryRepositoryIntegrationTests(
    MemoryRepositoryContract,
    unittest.IsolatedAsyncioTestCase,
):
    async def asyncSetUp(self) -> None:
        base_settings = EnvironmentRedisSTMBackendConfigLoader().load()
        self.prefix = f"stm:integration:{uuid4()}:"
        self.settings = replace(
            base_settings,
            repository=replace(
                base_settings.repository,
                key_prefix=self.prefix,
                ttl_seconds=60,
            ),
        )
        self.redis = create_redis_client(self.settings)
        self.repository = build_redis_repository(
            self.settings,
            self.redis,
        )

    async def asyncTearDown(self) -> None:
        keys = [
            key
            async for key in self.redis.scan_iter(
                match=f"{self.prefix}*",
                count=100,
            )
        ]
        if keys:
            await self.redis.delete(*keys)
        await self.redis.aclose()

    async def test_ttl_is_applied_and_refreshed_on_save(self) -> None:
        memory = make_memory(session_id="ttl")
        await self.repository.create(memory)
        initial_ttl = await self.redis.ttl(f"{self.prefix}ttl")

        await self.repository.save(memory, expected_revision=0)
        refreshed_ttl = await self.redis.ttl(f"{self.prefix}ttl")

        self.assertGreater(initial_ttl, 0)
        self.assertLessEqual(initial_ttl, 60)
        self.assertGreater(refreshed_ttl, 0)
        self.assertLessEqual(refreshed_ttl, 60)

    async def test_unversioned_payload_is_rejected_on_load(self) -> None:
        memory = make_memory(session_id="legacy")
        await self.redis.set(
            f"{self.prefix}legacy",
            memory.model_dump_json(exclude={"schema_version"}),
            ex=60,
        )

        with self.assertRaises(MemoryPersistenceError):
            await self.repository.load("legacy")
