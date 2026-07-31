"""Repository contract tests against a real disposable Redis namespace."""

import os
import unittest
from dataclasses import replace
from uuid import uuid4

from agent_stm.bootstrap import (
    build_redis_repository,
    create_redis_client,
)
from agent_stm.configuration import EnvironmentSettingsProvider
from tests.contracts.memory_repository_contract import (
    MemoryRepositoryContract,
)
from tests.helpers import make_memory

HAS_REDIS_CONFIG = bool(
    os.getenv("STM_REDIS_URL")
    or (
        os.getenv("REDIS_HOST")
        and os.getenv("REDIS_PORT")
        and os.getenv("REDIS_PASSWORD")
    )
)


@unittest.skipUnless(
    HAS_REDIS_CONFIG,
    "Set STM_REDIS_URL or REDIS_HOST/REDIS_PORT/REDIS_PASSWORD to run "
    "tests against a real disposable Redis database",
)
class RedisMemoryRepositoryIntegrationTests(
    MemoryRepositoryContract,
    unittest.IsolatedAsyncioTestCase,
):
    async def asyncSetUp(self) -> None:
        base_settings = EnvironmentSettingsProvider().load()
        self.prefix = f"stm:integration:{uuid4()}:"
        self.settings = replace(
            base_settings,
            stm=replace(
                base_settings.stm,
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

    async def test_legacy_unversioned_payload_is_migrated_on_load(self) -> None:
        memory = make_memory(session_id="legacy")
        payload = memory.model_dump(mode="json")
        payload.pop("schema_version")
        await self.redis.set(
            f"{self.prefix}legacy",
            memory.__class__.model_validate(payload).model_dump_json(
                exclude={"schema_version"}
            ),
            ex=60,
        )

        loaded = await self.repository.load("legacy")

        self.assertEqual(loaded.schema_version, 1)
