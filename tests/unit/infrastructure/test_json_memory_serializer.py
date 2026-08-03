"""Tests for strict current-schema STM JSON serialization."""

import json
import unittest

from agent_stm.infrastructure.serialization.json_memory_serializer import (
    JsonMemorySerializer,
)
from tests.helpers import make_memory


class JsonMemorySerializerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.serializer = JsonMemorySerializer()

    def test_round_trips_current_schema(self) -> None:
        memory = make_memory()

        deserialized = self.serializer.deserialize(self.serializer.serialize(memory))

        self.assertEqual(deserialized, memory)

    def test_rejects_payload_without_schema_version(self) -> None:
        payload = make_memory().model_dump_json(exclude={"schema_version"})

        with self.assertRaisesRegex(ValueError, "must include schema_version"):
            self.serializer.deserialize(payload)

    def test_rejects_older_schema_version(self) -> None:
        payload = make_memory().model_dump(mode="json")
        payload["schema_version"] = 0

        with self.assertRaisesRegex(ValueError, "older"):
            self.serializer.deserialize(_json_payload(payload))

    def test_rejects_newer_schema_version(self) -> None:
        payload = make_memory().model_dump(mode="json")
        payload["schema_version"] = 2

        with self.assertRaisesRegex(ValueError, "newer"):
            self.serializer.deserialize(_json_payload(payload))


def _json_payload(payload: dict[str, object]) -> str:
    return json.dumps(payload)
