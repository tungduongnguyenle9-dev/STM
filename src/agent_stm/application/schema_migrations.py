"""Upgrade persisted STM mappings before domain validation."""

from collections.abc import Mapping
from typing import Any, Final

from agent_stm.domain.schema import CURRENT_SCHEMA_VERSION

LEGACY_SCHEMA_VERSION: Final = 0


def migrate_memory_payload(payload: Mapping[str, Any]) -> dict[str, Any]:
    """Return a current-version copy of a persisted STM payload.

    Payloads written before explicit versioning did not contain
    ``schema_version`` and are treated as version zero.
    """

    migrated = dict(payload)
    raw_version = migrated.get("schema_version", LEGACY_SCHEMA_VERSION)
    if not isinstance(raw_version, int) or isinstance(raw_version, bool):
        raise ValueError("schema_version must be an integer")
    if raw_version < LEGACY_SCHEMA_VERSION:
        raise ValueError("schema_version must not be negative")
    if raw_version > CURRENT_SCHEMA_VERSION:
        raise ValueError("Persisted STM schema is newer than this application supports")

    version = raw_version
    while version < CURRENT_SCHEMA_VERSION:
        migration = _MIGRATIONS.get(version)
        if migration is None:
            raise ValueError(
                f"No STM schema migration is registered for version {version}"
            )
        migrated = migration(migrated)
        version += 1

    migrated["schema_version"] = CURRENT_SCHEMA_VERSION
    return migrated


def _migrate_v0_to_v1(payload: dict[str, Any]) -> dict[str, Any]:
    migrated = dict(payload)
    migrated["schema_version"] = 1
    return migrated


_MIGRATIONS: Final = {
    0: _migrate_v0_to_v1,
}
