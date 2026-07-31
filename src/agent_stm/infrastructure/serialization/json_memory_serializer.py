"""Version-aware JSON serialization for short-term memory."""

import json
from typing import Any

from agent_stm.application.schema_migrations import migrate_memory_payload
from agent_stm.domain.short_term_memory import ShortTermMemory


class JsonMemorySerializer:
    """Serialize current aggregates and upgrade older payloads on read."""

    def serialize(self, memory: ShortTermMemory) -> str:
        return memory.model_dump_json()

    def deserialize(self, payload: str | bytes) -> ShortTermMemory:
        decoded: Any = json.loads(payload)
        if not isinstance(decoded, dict):
            raise ValueError("Persisted STM JSON must contain an object")
        migrated = migrate_memory_payload(decoded)
        return ShortTermMemory.model_validate(migrated)
