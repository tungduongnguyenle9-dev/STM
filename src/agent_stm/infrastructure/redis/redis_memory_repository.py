"""Asynchronous Redis adapter for complete short-term memory aggregates."""

import asyncio
from collections.abc import Awaitable, Callable
from time import perf_counter
from typing import Final, TypeVar

from redis.asyncio import Redis
from redis.exceptions import (
    ConnectionError as RedisConnectionError,
)
from redis.exceptions import RedisError
from redis.exceptions import TimeoutError as RedisTimeoutError

from agent_stm.application.interfaces.memory_repository import MemoryRepository
from agent_stm.application.interfaces.observability import (
    NoOpRepositoryOperationObserver,
    RepositoryOperationEvent,
    RepositoryOperationObserver,
)
from agent_stm.domain.exceptions import (
    MemoryAlreadyExistsError,
    MemoryConflictError,
    MemoryNotFoundError,
    MemoryPersistenceError,
)
from agent_stm.domain.short_term_memory import ShortTermMemory
from agent_stm.infrastructure.redis.config import RedisRepositorySettings
from agent_stm.infrastructure.serialization import JsonMemorySerializer

_ResultT = TypeVar("_ResultT")
_NOT_FOUND: Final = 0
_SUCCESS: Final = 1
_CONFLICT: Final = 2
_INVALID_PAYLOAD: Final = 3
_RETRYABLE_READ_ERRORS: Final = (
    RedisConnectionError,
    RedisTimeoutError,
)

_SAVE_SCRIPT: Final = """
local current = redis.call("GET", KEYS[1])
if not current then
    return {0, -1}
end

local decoded_ok, decoded = pcall(cjson.decode, current)
if not decoded_ok
    or type(decoded) ~= "table"
    or type(decoded["revision"]) ~= "number"
    or decoded["revision"] < 0
    or decoded["revision"] % 1 ~= 0
then
    return {3, -1}
end

local expected_revision = tonumber(ARGV[1])
local actual_revision = decoded["revision"]
if actual_revision ~= expected_revision then
    return {2, actual_revision}
end

redis.call("SET", KEYS[1], ARGV[2], "EX", ARGV[3])
return {1, expected_revision + 1}
"""

_DELETE_SCRIPT: Final = """
local current = redis.call("GET", KEYS[1])
if not current then
    return {0, -1}
end

local decoded_ok, decoded = pcall(cjson.decode, current)
if not decoded_ok
    or type(decoded) ~= "table"
    or type(decoded["revision"]) ~= "number"
    or decoded["revision"] < 0
    or decoded["revision"] % 1 ~= 0
then
    return {3, -1}
end

local expected_revision = tonumber(ARGV[1])
local actual_revision = decoded["revision"]
if actual_revision ~= expected_revision then
    return {2, actual_revision}
end

redis.call("DEL", KEYS[1])
return {1, actual_revision}
"""


class RedisMemoryRepository(MemoryRepository):
    """Persist complete STM aggregates in Redis as versioned JSON."""

    def __init__(
        self,
        redis: Redis,
        config: RedisRepositorySettings,
        *,
        serializer: JsonMemorySerializer | None = None,
        observer: RepositoryOperationObserver | None = None,
        sleeper: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self._redis = redis
        self._key_prefix = config.key_prefix
        self._ttl_seconds = config.ttl_seconds
        self._read_retry_attempts = config.read_retry_attempts
        self._retry_base_delay_seconds = config.retry_base_delay_seconds
        self._serializer = serializer or JsonMemorySerializer()
        self._observer = observer or NoOpRepositoryOperationObserver()
        self._sleeper = sleeper

    async def create(self, memory: ShortTermMemory) -> ShortTermMemory:
        """Atomically persist a new revision-zero aggregate."""

        if memory.revision != 0:
            raise MemoryConflictError(
                memory.session_id,
                expected_revision=0,
                actual_revision=memory.revision,
            )

        payload = self._serialize(memory, operation="create")
        try:
            created = await self._execute_redis(
                "create",
                lambda: self._redis.set(
                    self._key(memory.session_id),
                    payload,
                    ex=self._ttl_seconds,
                    nx=True,
                ),
            )
        except RedisError as error:
            raise MemoryPersistenceError(
                "create",
                memory.session_id,
            ) from error

        if not created:
            raise MemoryAlreadyExistsError(memory.session_id)
        return memory

    async def load(self, session_id: str) -> ShortTermMemory:
        """Load, migrate, and validate a complete aggregate."""

        try:
            payload = await self._execute_redis(
                "load",
                lambda: self._redis.get(self._key(session_id)),
                retry_read=True,
            )
        except RedisError as error:
            raise MemoryPersistenceError("load", session_id) from error

        if payload is None:
            raise MemoryNotFoundError(session_id)
        return self._deserialize(payload, session_id=session_id)

    async def save(
        self,
        memory: ShortTermMemory,
        *,
        expected_revision: int,
    ) -> ShortTermMemory:
        """Atomically save and increment an aggregate revision."""

        if memory.revision != expected_revision:
            raise MemoryConflictError(
                memory.session_id,
                expected_revision=expected_revision,
                actual_revision=memory.revision,
            )

        persisted_memory = self._with_revision(
            memory,
            revision=expected_revision + 1,
        )
        payload = self._serialize(persisted_memory, operation="save")
        try:
            raw_result = await self._execute_redis(
                "save",
                lambda: self._redis.eval(
                    _SAVE_SCRIPT,
                    1,
                    self._key(memory.session_id),
                    expected_revision,
                    payload,
                    self._ttl_seconds,
                ),
            )
        except RedisError as error:
            raise MemoryPersistenceError(
                "save",
                memory.session_id,
            ) from error

        status, observed_revision = self._parse_script_result(
            raw_result,
            operation="save",
            session_id=memory.session_id,
        )
        self._raise_for_script_status(
            status,
            session_id=memory.session_id,
            expected_revision=expected_revision,
            actual_revision=observed_revision,
            operation="save",
        )
        if observed_revision != persisted_memory.revision:
            revision_error = ValueError(
                "Redis save script returned an unexpected revision"
            )
            raise MemoryPersistenceError(
                "save",
                memory.session_id,
            ) from revision_error
        return persisted_memory

    async def delete(
        self,
        session_id: str,
        *,
        expected_revision: int,
    ) -> None:
        """Atomically delete an aggregate when its revision still matches."""

        try:
            raw_result = await self._execute_redis(
                "delete",
                lambda: self._redis.eval(
                    _DELETE_SCRIPT,
                    1,
                    self._key(session_id),
                    expected_revision,
                ),
            )
        except RedisError as error:
            raise MemoryPersistenceError("delete", session_id) from error

        status, observed_revision = self._parse_script_result(
            raw_result,
            operation="delete",
            session_id=session_id,
        )
        self._raise_for_script_status(
            status,
            session_id=session_id,
            expected_revision=expected_revision,
            actual_revision=observed_revision,
            operation="delete",
        )

    async def _execute_redis(
        self,
        operation: str,
        call: Callable[[], Awaitable[_ResultT]],
        *,
        retry_read: bool = False,
    ) -> _ResultT:
        attempts = self._read_retry_attempts if retry_read else 1
        for attempt in range(1, attempts + 1):
            started_at = perf_counter()
            try:
                result = await call()
            except RedisError as error:
                can_retry = (
                    retry_read
                    and attempt < attempts
                    and isinstance(error, _RETRYABLE_READ_ERRORS)
                )
                self._record(
                    RepositoryOperationEvent(
                        backend="redis",
                        operation=operation,
                        outcome="retry" if can_retry else "error",
                        duration_seconds=perf_counter() - started_at,
                        attempt=attempt,
                        error_type=type(error).__name__,
                    )
                )
                if not can_retry:
                    raise
                delay = self._retry_base_delay_seconds * (2 ** (attempt - 1))
                await self._sleeper(delay)
            else:
                self._record(
                    RepositoryOperationEvent(
                        backend="redis",
                        operation=operation,
                        outcome="success",
                        duration_seconds=perf_counter() - started_at,
                        attempt=attempt,
                    )
                )
                return result

        raise RuntimeError("Redis retry loop completed without a result")

    def _record(self, event: RepositoryOperationEvent) -> None:
        try:
            self._observer.record(event)
        except Exception:
            # Telemetry must never change persistence behavior.
            return

    def _key(self, session_id: str) -> str:
        return f"{self._key_prefix}{session_id}"

    def _serialize(
        self,
        memory: ShortTermMemory,
        *,
        operation: str,
    ) -> str:
        try:
            return self._serializer.serialize(memory)
        except Exception as error:
            raise MemoryPersistenceError(
                operation,
                memory.session_id,
            ) from error

    def _deserialize(
        self,
        payload: str | bytes,
        *,
        session_id: str,
    ) -> ShortTermMemory:
        try:
            memory = self._serializer.deserialize(payload)
            if memory.session_id != session_id:
                raise ValueError(
                    "Stored short-term memory session_id does not match its key"
                )
            return memory
        except Exception as error:
            raise MemoryPersistenceError("load", session_id) from error

    @staticmethod
    def _with_revision(
        memory: ShortTermMemory,
        *,
        revision: int,
    ) -> ShortTermMemory:
        memory_data = memory.model_dump(mode="python")
        memory_data["revision"] = revision
        return ShortTermMemory.model_validate(memory_data)

    @staticmethod
    def _parse_script_result(
        raw_result: object,
        *,
        operation: str,
        session_id: str,
    ) -> tuple[int, int]:
        try:
            if not isinstance(raw_result, (list, tuple)) or len(raw_result) != 2:
                raise TypeError("Redis script returned an invalid result")
            return int(raw_result[0]), int(raw_result[1])
        except (TypeError, ValueError, IndexError) as error:
            raise MemoryPersistenceError(operation, session_id) from error

    @staticmethod
    def _raise_for_script_status(
        status: int,
        *,
        session_id: str,
        expected_revision: int,
        actual_revision: int,
        operation: str,
    ) -> None:
        if status == _SUCCESS:
            return
        if status == _NOT_FOUND:
            raise MemoryNotFoundError(session_id)
        if status == _CONFLICT:
            raise MemoryConflictError(
                session_id,
                expected_revision=expected_revision,
                actual_revision=actual_revision,
            )
        if status == _INVALID_PAYLOAD:
            error = ValueError(
                "Stored short-term memory has an invalid revision payload"
            )
            raise MemoryPersistenceError(operation, session_id) from error
        error = ValueError(f"Redis script returned unknown status {status}")
        raise MemoryPersistenceError(operation, session_id) from error
