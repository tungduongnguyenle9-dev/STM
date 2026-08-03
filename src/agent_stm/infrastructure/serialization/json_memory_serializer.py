"""Strict current-schema JSON serialization for short-term memory."""

import json
from typing import Any

from agent_stm.domain.schema import CURRENT_SCHEMA_VERSION
from agent_stm.domain.short_term_memory import ShortTermMemory


class JsonMemorySerializer:
    """Serialize and validate aggregates using the current schema only."""

    def serialize(self, memory: ShortTermMemory) -> str:
        return json.dumps(
            memory.model_dump(mode="json"),
            allow_nan=False,
            ensure_ascii=False,
            separators=(",", ":"),
        )

    def deserialize(self, payload: str | bytes) -> ShortTermMemory:
        decoded: Any = json.loads(
            payload,
            object_pairs_hook=_reject_duplicate_keys,
            parse_constant=_reject_non_finite_number,
        )
        if not isinstance(decoded, dict):
            raise ValueError("Persisted STM JSON must contain an object")
        _require_current_schema_version(decoded)
        return ShortTermMemory.model_validate(decoded)


def _require_current_schema_version(payload: dict[str, Any]) -> None:
    if "schema_version" not in payload:
        raise ValueError("Persisted STM JSON must include schema_version")

    raw_version = payload["schema_version"]
    if not isinstance(raw_version, int) or isinstance(raw_version, bool):
        raise ValueError("schema_version must be an integer")
    if raw_version < CURRENT_SCHEMA_VERSION:
        raise ValueError(
            "Persisted STM schema is older than this application supports; "
            "automatic migration is not supported"
        )
    if raw_version > CURRENT_SCHEMA_VERSION:
        raise ValueError("Persisted STM schema is newer than this application supports")


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Persisted STM JSON contains duplicate key {key!r}")
        result[key] = value
    return result


def _reject_non_finite_number(value: str) -> None:
    raise ValueError(f"Persisted STM JSON contains non-finite number {value}")
