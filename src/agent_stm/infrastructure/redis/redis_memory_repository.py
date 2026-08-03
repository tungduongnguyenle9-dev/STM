"""Asynchronous Redis adapter for complete short-term memory aggregates."""

import asyncio
from collections.abc import Awaitable, Callable
from random import uniform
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
    OperationOutcome,
    RepositoryOperationEvent,
    RepositoryOperationObserver,
)
from agent_stm.domain.exceptions import (
    MemoryAlreadyExistsError,
    MemoryConflictError,
    MemoryNotFoundError,
    MemoryPayloadTooLargeError,
    MemoryPersistenceError,
)
from agent_stm.domain.short_term_memory import ShortTermMemory
from agent_stm.infrastructure.serialization import JsonMemorySerializer

from .settings import RedisRepositorySettings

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
        jitter: Callable[[float], float] | None = None,
    ) -> None:
        self._redis = redis
        self._key_prefix = config.key_prefix
        self._ttl_seconds = config.ttl_seconds
        self._max_payload_bytes = config.max_payload_bytes
        self._read_retry_attempts = config.read_retry_attempts
        self._retry_base_delay_seconds = config.retry_base_delay_seconds
        self._retry_max_delay_seconds = config.retry_max_delay_seconds
        self._serializer = serializer or JsonMemorySerializer()
        self._observer = observer or NoOpRepositoryOperationObserver()
        self._sleeper = sleeper
        self._jitter = jitter or _with_equal_jitter

    async def create(self, memory: ShortTermMemory) -> ShortTermMemory:
        """Atomically persist a new revision-zero aggregate."""

        started_at = perf_counter()
        if memory.revision != 0:
            self._record_repository_outcome(
                "create",
                "conflict",
                started_at=started_at,
                error_type="MemoryConflictError",
            )
            raise MemoryConflictError(
                memory.session_id,
                expected_revision=0,
                actual_revision=memory.revision,
            )

        try:
            payload = self._serialize(memory, operation="create")
        except Exception as error:
            self._record_repository_outcome(
                "create",
                "error",
                started_at=started_at,
                error_type=type(error).__name__,
            )
            raise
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
            self._record_repository_outcome(
                "create",
                "error",
                started_at=started_at,
                error_type=type(error).__name__,
            )
            raise MemoryPersistenceError(
                "create",
                memory.session_id,
            ) from error

        if not created:
            self._record_repository_outcome(
                "create",
                "already_exists",
                started_at=started_at,
                error_type="MemoryAlreadyExistsError",
            )
            raise MemoryAlreadyExistsError(memory.session_id)
        self._record_repository_outcome(
            "create",
            "success",
            started_at=started_at,
        )
        return memory

    async def load(self, session_id: str) -> ShortTermMemory:
        """Load and validate a current-schema aggregate."""

        started_at = perf_counter()
        try:
            payload = await self._execute_redis(
                "load",
                lambda: self._redis.get(self._key(session_id)),
                retry_read=True,
            )
        except RedisError as error:
            self._record_repository_outcome(
                "load",
                "error",
                started_at=started_at,
                error_type=type(error).__name__,
            )
            raise MemoryPersistenceError("load", session_id) from error

        if payload is None:
            self._record_repository_outcome(
                "load",
                "not_found",
                started_at=started_at,
                error_type="MemoryNotFoundError",
            )
            raise MemoryNotFoundError(session_id)
        try:
            memory = self._deserialize(payload, session_id=session_id)
        except Exception as error:
            self._record_repository_outcome(
                "load",
                "error",
                started_at=started_at,
                error_type=type(error).__name__,
            )
            raise
        self._record_repository_outcome(
            "load",
            "success",
            started_at=started_at,
        )
        return memory

    async def save(
        self,
        memory: ShortTermMemory,
        *,
        expected_revision: int,
    ) -> ShortTermMemory:
        """Atomically save and increment an aggregate revision."""

        started_at = perf_counter()
        if memory.revision != expected_revision:
            self._record_repository_outcome(
                "save",
                "conflict",
                started_at=started_at,
                error_type="MemoryConflictError",
            )
            raise MemoryConflictError(
                memory.session_id,
                expected_revision=expected_revision,
                actual_revision=memory.revision,
            )

        persisted_memory = self._with_revision(
            memory,
            revision=expected_revision + 1,
        )
        try:
            payload = self._serialize(persisted_memory, operation="save")
        except Exception as error:
            self._record_repository_outcome(
                "save",
                "error",
                started_at=started_at,
                error_type=type(error).__name__,
            )
            raise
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
            self._record_repository_outcome(
                "save",
                "error",
                started_at=started_at,
                error_type=type(error).__name__,
            )
            raise MemoryPersistenceError(
                "save",
                memory.session_id,
            ) from error

        try:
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
        except Exception as error:
            outcome: OperationOutcome = (
                "not_found"
                if isinstance(error, MemoryNotFoundError)
                else "conflict"
                if isinstance(error, MemoryConflictError)
                else "error"
            )
            self._record_repository_outcome(
                "save",
                outcome,
                started_at=started_at,
                error_type=type(error).__name__,
            )
            raise
        if observed_revision != persisted_memory.revision:
            revision_error = ValueError(
                "Redis save script returned an unexpected revision"
            )
            persistence_error = MemoryPersistenceError(
                "save",
                memory.session_id,
            )
            self._record_repository_outcome(
                "save",
                "error",
                started_at=started_at,
                error_type=type(persistence_error).__name__,
            )
            raise persistence_error from revision_error
        self._record_repository_outcome(
            "save",
            "success",
            started_at=started_at,
        )
        return persisted_memory

    async def delete(
        self,
        session_id: str,
        *,
        expected_revision: int,
    ) -> None:
        """Atomically delete an aggregate when its revision still matches."""

        started_at = perf_counter()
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
            self._record_repository_outcome(
                "delete",
                "error",
                started_at=started_at,
                error_type=type(error).__name__,
            )
            raise MemoryPersistenceError("delete", session_id) from error

        try:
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
        except Exception as error:
            outcome: OperationOutcome = (
                "not_found"
                if isinstance(error, MemoryNotFoundError)
                else "conflict"
                if isinstance(error, MemoryConflictError)
                else "error"
            )
            self._record_repository_outcome(
                "delete",
                outcome,
                started_at=started_at,
                error_type=type(error).__name__,
            )
            raise
        self._record_repository_outcome(
            "delete",
            "success",
            started_at=started_at,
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
                        phase="backend",
                    )
                )
                if not can_retry:
                    raise
                maximum_delay = min(
                    self._retry_base_delay_seconds * (2 ** (attempt - 1)),
                    self._retry_max_delay_seconds,
                )
                await self._sleeper(self._jitter(maximum_delay))
            else:
                self._record(
                    RepositoryOperationEvent(
                        backend="redis",
                        operation=operation,
                        outcome="success",
                        duration_seconds=perf_counter() - started_at,
                        attempt=attempt,
                        phase="backend",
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

    def _record_repository_outcome(
        self,
        operation: str,
        outcome: OperationOutcome,
        *,
        started_at: float,
        error_type: str | None = None,
    ) -> None:
        self._record(
            RepositoryOperationEvent(
                backend="redis",
                operation=operation,
                outcome=outcome,
                duration_seconds=perf_counter() - started_at,
                attempt=1,
                error_type=error_type,
                phase="repository",
            )
        )

    def _key(self, session_id: str) -> str:
        return f"{self._key_prefix}{session_id}"

    def _serialize(
        self,
        memory: ShortTermMemory,
        *,
        operation: str,
    ) -> str:
        try:
            payload = self._serializer.serialize(memory)
            actual_bytes = len(payload.encode("utf-8"))
            if actual_bytes > self._max_payload_bytes:
                raise MemoryPayloadTooLargeError(
                    memory.session_id,
                    actual_bytes=actual_bytes,
                    maximum_bytes=self._max_payload_bytes,
                )
            return payload
        except MemoryPayloadTooLargeError:
            raise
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


def _with_equal_jitter(maximum_delay: float) -> float:
    return uniform(maximum_delay / 2, maximum_delay)
