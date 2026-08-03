"""Unit tests for the Redis repository adapter."""

import unittest
from unittest.mock import AsyncMock

from redis.exceptions import ConnectionError, RedisError

from agent_stm.application.interfaces.observability import (
    RepositoryOperationEvent,
)
from agent_stm.domain.conversation_summary import ConversationSummary
from agent_stm.domain.exceptions import (
    MemoryAlreadyExistsError,
    MemoryConflictError,
    MemoryNotFoundError,
    MemoryPayloadTooLargeError,
    MemoryPersistenceError,
)
from agent_stm.infrastructure.redis.redis_memory_repository import (
    _DELETE_SCRIPT,
    _SAVE_SCRIPT,
    RedisMemoryRepository,
)
from agent_stm.infrastructure.redis.settings import RedisRepositorySettings
from tests.helpers import make_memory


class RedisRepositorySettingsTests(unittest.TestCase):
    def test_accepts_explicit_valid_values(self) -> None:
        config = RedisRepositorySettings(key_prefix="stm:test:", ttl_seconds=60)
        self.assertEqual(config.key_prefix, "stm:test:")
        self.assertEqual(config.ttl_seconds, 60)

    def test_rejects_invalid_key_prefix(self) -> None:
        for value, error in ((None, TypeError), (1, TypeError), (" ", ValueError)):
            with self.subTest(value=value), self.assertRaises(error):
                RedisRepositorySettings(  # type: ignore[arg-type]
                    key_prefix=value,
                    ttl_seconds=60,
                )

    def test_rejects_invalid_ttl(self) -> None:
        for value, error in (
            (True, TypeError),
            (1.5, TypeError),
            (0, ValueError),
            (-1, ValueError),
        ):
            with self.subTest(value=value), self.assertRaises(error):
                RedisRepositorySettings(
                    key_prefix="stm:",
                    ttl_seconds=value,  # type: ignore[arg-type]
                )


class RedisMemoryRepositoryTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.redis = AsyncMock()
        self.repository = RedisMemoryRepository(
            self.redis,
            RedisRepositorySettings(
                key_prefix="stm:test:",
                ttl_seconds=300,
                read_retry_attempts=1,
            ),
        )

    async def test_create_stores_complete_json_with_ttl_and_nx(self) -> None:
        memory = make_memory()
        self.redis.set.return_value = True

        returned = await self.repository.create(memory)

        self.assertIs(returned, memory)
        self.redis.set.assert_awaited_once()
        key, payload = self.redis.set.await_args.args
        self.assertEqual(key, "stm:test:session-1")
        self.assertEqual(
            self.repository._deserialize(payload, session_id="session-1"),
            memory,
        )
        self.assertEqual(self.redis.set.await_args.kwargs, {"ex": 300, "nx": True})

    async def test_create_requires_revision_zero_without_calling_redis(self) -> None:
        memory = make_memory(revision=2)

        with self.assertRaises(MemoryConflictError) as raised:
            await self.repository.create(memory)

        self.assertEqual(raised.exception.expected_revision, 0)
        self.assertEqual(raised.exception.actual_revision, 2)
        self.redis.set.assert_not_awaited()

    async def test_create_existing_session_raises_stable_exception(self) -> None:
        self.redis.set.return_value = False

        with self.assertRaises(MemoryAlreadyExistsError) as raised:
            await self.repository.create(make_memory())

        self.assertEqual(raised.exception.session_id, "session-1")

    async def test_create_translates_redis_error(self) -> None:
        self.redis.set.side_effect = RedisError("unavailable")

        with self.assertRaises(MemoryPersistenceError) as raised:
            await self.repository.create(make_memory())

        self.assertEqual(raised.exception.operation, "create")
        self.assertIsInstance(raised.exception.__cause__, RedisError)

    async def test_create_rejects_payload_over_byte_budget(self) -> None:
        memory = make_memory()
        memory.conversation_summary = ConversationSummary(
            summary_id="summary-1",
            content="x" * 5_000,
            created_at=memory.last_updated_at,
        )
        repository = RedisMemoryRepository(
            self.redis,
            RedisRepositorySettings(
                key_prefix="stm:test:",
                ttl_seconds=300,
                max_payload_bytes=4_096,
            ),
        )

        with self.assertRaises(MemoryPayloadTooLargeError):
            await repository.create(memory)

        self.redis.set.assert_not_awaited()

    async def test_load_deserializes_aggregate(self) -> None:
        memory = make_memory(revision=3)
        self.redis.get.return_value = memory.model_dump_json().encode()

        loaded = await self.repository.load("session-1")

        self.assertEqual(loaded, memory)
        self.redis.get.assert_awaited_once_with("stm:test:session-1")

    async def test_load_missing_session_raises_not_found(self) -> None:
        self.redis.get.return_value = None

        with self.assertRaises(MemoryNotFoundError):
            await self.repository.load("missing")

    async def test_load_rejects_invalid_or_mismatched_payload(self) -> None:
        payloads = (
            b"not-json",
            make_memory(session_id="other").model_dump_json(),
        )
        for payload in payloads:
            with self.subTest(payload=payload):
                self.redis.get.return_value = payload
                with self.assertRaises(MemoryPersistenceError) as raised:
                    await self.repository.load("session-1")
                self.assertEqual(raised.exception.operation, "load")
                self.assertIsNotNone(raised.exception.__cause__)

    async def test_load_translates_redis_error(self) -> None:
        self.redis.get.side_effect = RedisError("unavailable")

        with self.assertRaises(MemoryPersistenceError) as raised:
            await self.repository.load("session-1")

        self.assertEqual(raised.exception.operation, "load")
        self.assertIsInstance(raised.exception.__cause__, RedisError)

    async def test_load_retries_only_transient_read_errors(self) -> None:
        memory = make_memory()
        self.redis.get.side_effect = [
            ConnectionError("temporary"),
            memory.model_dump_json(),
        ]
        sleeper = AsyncMock()
        observer = RecordingObserver()
        repository = RedisMemoryRepository(
            self.redis,
            RedisRepositorySettings(
                key_prefix="stm:test:",
                ttl_seconds=300,
                read_retry_attempts=3,
                retry_base_delay_seconds=0.25,
            ),
            observer=observer,
            sleeper=sleeper,
            jitter=lambda delay: delay,
        )

        loaded = await repository.load("session-1")

        self.assertEqual(loaded, memory)
        self.assertEqual(self.redis.get.await_count, 2)
        sleeper.assert_awaited_once_with(0.25)
        self.assertEqual(
            [event.outcome for event in observer.events],
            ["retry", "success", "success"],
        )
        self.assertEqual([event.attempt for event in observer.events], [1, 2, 1])
        self.assertEqual(
            [event.phase for event in observer.events],
            ["backend", "backend", "repository"],
        )

    async def test_observer_failure_does_not_break_persistence(self) -> None:
        self.redis.get.return_value = make_memory().model_dump_json()
        repository = RedisMemoryRepository(
            self.redis,
            RedisRepositorySettings(
                key_prefix="stm:test:",
                ttl_seconds=300,
                read_retry_attempts=1,
            ),
            observer=FailingObserver(),
        )

        loaded = await repository.load("session-1")

        self.assertEqual(loaded.session_id, "session-1")

    async def test_load_rejects_payload_without_schema_version(
        self,
    ) -> None:
        self.redis.get.return_value = make_memory().model_dump_json(
            exclude={"schema_version"}
        )

        with self.assertRaises(MemoryPersistenceError):
            await self.repository.load("session-1")

    async def test_load_rejects_newer_schema_version(self) -> None:
        payload = make_memory().model_dump(mode="json")
        payload["schema_version"] = 999
        self.redis.get.return_value = payload_json(payload)

        with self.assertRaises(MemoryPersistenceError):
            await self.repository.load("session-1")

    async def test_save_uses_atomic_script_and_returns_incremented_revision(
        self,
    ) -> None:
        memory = make_memory(revision=4)
        self.redis.eval.return_value = [1, 5]

        saved = await self.repository.save(memory, expected_revision=4)

        self.assertEqual(memory.revision, 4)
        self.assertEqual(saved.revision, 5)
        args = self.redis.eval.await_args.args
        self.assertEqual(args[0], _SAVE_SCRIPT)
        self.assertEqual(args[1:4], (1, "stm:test:session-1", 4))
        persisted_payload = args[4]
        self.assertEqual(args[5], 300)
        self.assertEqual(
            self.repository._deserialize(
                persisted_payload,
                session_id="session-1",
            ).revision,
            5,
        )

    async def test_save_rejects_memory_revision_mismatch_before_redis(self) -> None:
        with self.assertRaises(MemoryConflictError) as raised:
            await self.repository.save(
                make_memory(revision=3),
                expected_revision=2,
            )

        self.assertEqual(raised.exception.expected_revision, 2)
        self.assertEqual(raised.exception.actual_revision, 3)
        self.redis.eval.assert_not_awaited()

    async def test_save_maps_script_statuses(self) -> None:
        cases = (
            ([0, -1], MemoryNotFoundError),
            ([2, 8], MemoryConflictError),
            ([3, -1], MemoryPersistenceError),
            ([99, -1], MemoryPersistenceError),
        )
        for result, expected_error in cases:
            with self.subTest(result=result):
                self.redis.eval.reset_mock()
                self.redis.eval.return_value = result
                with self.assertRaises(expected_error) as raised:
                    await self.repository.save(
                        make_memory(revision=4),
                        expected_revision=4,
                    )
                if isinstance(raised.exception, MemoryConflictError):
                    self.assertEqual(raised.exception.actual_revision, 8)

    async def test_save_rejects_malformed_script_result(self) -> None:
        for result in (None, [], [1], [1, 2, 3], ["bad", 1]):
            with self.subTest(result=result):
                self.redis.eval.return_value = result
                with self.assertRaises(MemoryPersistenceError) as raised:
                    await self.repository.save(
                        make_memory(revision=4),
                        expected_revision=4,
                    )
                self.assertEqual(raised.exception.operation, "save")

    async def test_save_rejects_unexpected_success_revision(self) -> None:
        self.redis.eval.return_value = [1, 9]

        with self.assertRaises(MemoryPersistenceError) as raised:
            await self.repository.save(
                make_memory(revision=4),
                expected_revision=4,
            )

        self.assertIsInstance(raised.exception.__cause__, ValueError)

    async def test_save_translates_redis_error(self) -> None:
        self.redis.eval.side_effect = RedisError("unavailable")

        with self.assertRaises(MemoryPersistenceError) as raised:
            await self.repository.save(
                make_memory(revision=4),
                expected_revision=4,
            )

        self.assertEqual(raised.exception.operation, "save")
        self.assertIsInstance(raised.exception.__cause__, RedisError)

    async def test_delete_uses_atomic_script(self) -> None:
        self.redis.eval.return_value = [1, 3]

        returned = await self.repository.delete(
            "session-1",
            expected_revision=3,
        )

        self.assertIsNone(returned)
        self.redis.eval.assert_awaited_once_with(
            _DELETE_SCRIPT,
            1,
            "stm:test:session-1",
            3,
        )

    async def test_delete_maps_script_statuses(self) -> None:
        cases = (
            ([0, -1], MemoryNotFoundError),
            ([2, 8], MemoryConflictError),
            ([3, -1], MemoryPersistenceError),
            ([99, -1], MemoryPersistenceError),
        )
        for result, expected_error in cases:
            with self.subTest(result=result):
                self.redis.eval.reset_mock()
                self.redis.eval.return_value = result
                with self.assertRaises(expected_error) as raised:
                    await self.repository.delete(
                        "session-1",
                        expected_revision=4,
                    )
                if isinstance(raised.exception, MemoryConflictError):
                    self.assertEqual(raised.exception.actual_revision, 8)

    async def test_delete_translates_redis_error(self) -> None:
        self.redis.eval.side_effect = RedisError("unavailable")

        with self.assertRaises(MemoryPersistenceError) as raised:
            await self.repository.delete(
                "session-1",
                expected_revision=4,
            )

        self.assertEqual(raised.exception.operation, "delete")
        self.assertIsInstance(raised.exception.__cause__, RedisError)


class RecordingObserver:
    def __init__(self) -> None:
        self.events: list[RepositoryOperationEvent] = []

    def record(self, event: RepositoryOperationEvent) -> None:
        self.events.append(event)


class FailingObserver:
    def record(self, event: RepositoryOperationEvent) -> None:
        del event
        raise RuntimeError("telemetry unavailable")


def payload_json(payload: dict[str, object]) -> str:
    import json

    return json.dumps(payload)
