"""Validation tests for the STM aggregate and child models."""

import unittest
from datetime import datetime

from pydantic import ValidationError

from agent_stm.domain.conversation_summary import ConversationSummary
from agent_stm.domain.enums import FactStatus, FactValueType
from agent_stm.domain.open_question import OpenQuestion
from agent_stm.domain.recent_message import RecentMessage
from agent_stm.domain.short_term_memory import ShortTermMemory
from agent_stm.domain.task_state import TaskState
from agent_stm.domain.temporary_fact import TemporaryFact
from agent_stm.domain.tool_state import ToolState
from tests.helpers import NOW, make_memory, make_task, make_task_state


class TaskStateTests(unittest.TestCase):
    def test_current_step_must_be_pending(self) -> None:
        with self.assertRaisesRegex(
            ValidationError,
            "current_step must be included in pending_steps",
        ):
            TaskState(
                task_id="task-1",
                status="in_progress",
                pending_steps=["other"],
                current_step="current",
            )

    def test_idle_task_cannot_have_current_step(self) -> None:
        with self.assertRaisesRegex(
            ValidationError,
            "idle task must not have current_step",
        ):
            TaskState(
                pending_steps=["step-1"],
                current_step="step-1",
            )

    def test_completed_task_cannot_have_pending_steps(self) -> None:
        with self.assertRaisesRegex(
            ValidationError,
            "completed task must not have pending_steps",
        ):
            TaskState(status="completed", pending_steps=["step-1"])

    def test_non_active_state_requires_reason(self) -> None:
        for status in ("waiting", "blocked", "paused"):
            with (
                self.subTest(status=status),
                self.assertRaisesRegex(
                    ValidationError,
                    "must include status_reason",
                ),
            ):
                TaskState(status=status)


class OpenQuestionTests(unittest.TestCase):
    def test_answered_question_requires_answer(self) -> None:
        with self.assertRaisesRegex(
            ValidationError,
            "answered question must include answer",
        ):
            OpenQuestion(
                question_id="q-1",
                question="Continue?",
                status="answered",
                answered_at=NOW,
                asked_at=NOW,
            )

    def test_open_question_cannot_contain_answer(self) -> None:
        with self.assertRaisesRegex(
            ValidationError,
            "open question must not include answer",
        ):
            OpenQuestion(
                question_id="q-1",
                question="Continue?",
                answer="Yes",
                asked_at=NOW,
            )

    def test_partial_answer_requires_answered_timestamp(self) -> None:
        with self.assertRaisesRegex(
            ValidationError,
            "must include answered_at",
        ):
            OpenQuestion(
                question_id="q-1",
                question="Continue?",
                status="partially_answered",
                answer="Maybe",
                asked_at=NOW,
            )

    def test_partial_answer_requires_content(self) -> None:
        with self.assertRaisesRegex(ValidationError, "must include answer"):
            OpenQuestion(
                question_id="q-1",
                question="Continue?",
                status="partially_answered",
                answered_at=NOW,
                asked_at=NOW,
            )


class TemporaryFactTests(unittest.TestCase):
    def test_value_must_match_declared_type(self) -> None:
        cases = (
            (FactValueType.TEXT, 1),
            (FactValueType.NUMBER, True),
            (FactValueType.BOOLEAN, "true"),
            (FactValueType.LIST, {"value": 1}),
            (FactValueType.DICT, ["value"]),
        )
        for value_type, value in cases:
            with (
                self.subTest(value_type=value_type),
                self.assertRaises(ValidationError),
            ):
                TemporaryFact(
                    fact_id="fact-1",
                    key="key",
                    value=value,
                    value_type=value_type,
                    source="user",
                    created_at=NOW,
                )

    def test_supported_values_are_accepted(self) -> None:
        cases = (
            (FactValueType.TEXT, "value"),
            (FactValueType.NUMBER, 1),
            (FactValueType.NUMBER, 1.5),
            (FactValueType.BOOLEAN, True),
            (FactValueType.LIST, ["value", 1]),
            (FactValueType.DICT, {"value": 1}),
        )
        for index, (value_type, value) in enumerate(cases):
            with self.subTest(value_type=value_type, value=value):
                fact = TemporaryFact(
                    fact_id=f"fact-{index}",
                    key=f"key-{index}",
                    value=value,
                    value_type=value_type,
                    source="user",
                    created_at=NOW,
                )
                self.assertEqual(fact.value, value)

    def test_non_finite_numbers_are_rejected(self) -> None:
        for value in (float("nan"), float("inf"), float("-inf")):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                TemporaryFact(
                    fact_id="fact-1",
                    key="number",
                    value=value,
                    value_type="number",
                    source="user",
                    created_at=NOW,
                )


class ToolStateTests(unittest.TestCase):
    def test_completed_tool_requires_completion_metadata(self) -> None:
        with self.assertRaisesRegex(ValidationError, "completed_at"):
            ToolState(
                tool_call_id="tool-1",
                tool_name="search",
                status="success",
                called_at=NOW,
            )

        with self.assertRaisesRegex(ValidationError, "error_message"):
            ToolState(
                tool_call_id="tool-1",
                tool_name="search",
                status="failed",
                called_at=NOW,
                completed_at=NOW,
            )


class RecentMessageTests(unittest.TestCase):
    def test_tool_messages_require_consistent_role_and_call_id(self) -> None:
        with self.assertRaisesRegex(ValidationError, "tool_result"):
            RecentMessage(
                message_id="message-1",
                role="assistant",
                content="result",
                message_type="tool_result",
                created_at=NOW,
            )

        message = RecentMessage(
            message_id="message-2",
            role="tool",
            content="result",
            message_type="tool_result",
            tool_call_id="tool-1",
            created_at=NOW,
        )
        self.assertEqual(message.tool_call_id, "tool-1")


class ShortTermMemoryTests(unittest.TestCase):
    def test_defaults_create_empty_valid_aggregate(self) -> None:
        memory = make_memory()

        self.assertEqual(memory.revision, 0)
        self.assertEqual(memory.schema_version, 1)
        self.assertIsNone(memory.current_task)
        self.assertIsNone(memory.task_state.task_id)
        self.assertEqual(memory.recent_messages, [])
        self.assertEqual(memory.tool_state, [])

    def test_task_state_identity_must_match_current_task(self) -> None:
        with self.assertRaisesRegex(
            ValidationError,
            "task_state.task_id must match current_task.task_id",
        ):
            ShortTermMemory(
                session_id="session-1",
                current_task=make_task("task-1"),
                task_state=make_task_state("task-2"),
                last_updated_at=NOW,
            )

    def test_task_state_cannot_reference_absent_task(self) -> None:
        with self.assertRaisesRegex(
            ValidationError,
            "task_state.task_id must be None",
        ):
            ShortTermMemory(
                session_id="session-1",
                task_state=make_task_state(),
                last_updated_at=NOW,
            )

    def test_duplicate_active_fact_key_for_same_task_is_rejected(self) -> None:
        facts = [
            TemporaryFact(
                fact_id=f"fact-{index}",
                key="budget",
                value=index,
                value_type="number",
                source="user",
                related_task_id="task-1",
                created_at=NOW,
            )
            for index in range(2)
        ]

        with self.assertRaisesRegex(
            ValidationError,
            "must not contain multiple active facts",
        ):
            ShortTermMemory(
                session_id="session-1",
                current_task=make_task(),
                task_state=make_task_state(),
                temporary_facts=facts,
                last_updated_at=NOW,
            )

    def test_superseded_fact_can_share_key_with_active_fact(self) -> None:
        common = {
            "key": "budget",
            "value_type": "number",
            "source": "user",
            "related_task_id": "task-1",
            "created_at": NOW,
        }
        facts = [
            TemporaryFact(
                fact_id="old",
                value=60,
                status=FactStatus.SUPERSEDED,
                **common,
            ),
            TemporaryFact(fact_id="new", value=50, **common),
        ]

        memory = ShortTermMemory(
            session_id="session-1",
            current_task=make_task(),
            task_state=make_task_state(),
            temporary_facts=facts,
            last_updated_at=NOW,
        )

        self.assertEqual(len(memory.temporary_facts), 2)

    def test_collection_capacity_is_enforced(self) -> None:
        messages = [
            {
                "message_id": f"message-{index}",
                "role": "user",
                "content": "content",
                "created_at": NOW,
            }
            for index in range(11)
        ]
        with self.assertRaises(ValidationError):
            ShortTermMemory(
                session_id="session-1",
                recent_messages=messages,
                last_updated_at=NOW,
            )

    def test_duplicate_collection_identifiers_are_rejected(self) -> None:
        message = {
            "message_id": "message-1",
            "role": "user",
            "content": "content",
            "created_at": NOW,
        }
        with self.assertRaisesRegex(ValidationError, "unique identifiers"):
            ShortTermMemory(
                session_id="session-1",
                recent_messages=[message, message],
                last_updated_at=NOW,
            )

    def test_naive_datetimes_and_extra_fields_are_rejected(self) -> None:
        with self.assertRaises(ValidationError):
            ShortTermMemory(
                session_id="session-1",
                last_updated_at=datetime(2026, 7, 31),
            )

        with self.assertRaisesRegex(ValidationError, "Extra inputs"):
            ShortTermMemory(
                session_id="session-1",
                last_updated_at=NOW,
                unexpected=True,
            )

    def test_summary_content_is_bounded(self) -> None:
        with self.assertRaises(ValidationError):
            ConversationSummary(
                summary_id="summary-1",
                content="x" * 16_001,
                created_at=NOW,
            )
