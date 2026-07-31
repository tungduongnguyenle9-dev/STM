"""Tests for persisted aggregate schema evolution."""

import unittest

from agent_stm.application.schema_migrations import migrate_memory_payload


class SchemaMigrationTests(unittest.TestCase):
    def test_missing_version_is_migrated_from_legacy_schema(self) -> None:
        migrated = migrate_memory_payload({"session_id": "legacy"})

        self.assertEqual(migrated["schema_version"], 1)

    def test_future_schema_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "newer"):
            migrate_memory_payload({"session_id": "future", "schema_version": 999})

    def test_input_mapping_is_not_mutated(self) -> None:
        original = {"session_id": "legacy"}

        migrate_memory_payload(original)

        self.assertNotIn("schema_version", original)
