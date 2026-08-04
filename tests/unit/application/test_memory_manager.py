"""Behavior tests for MemoryManager."""

import unittest
from datetime import UTC, datetime

from pydantic import ValidationError

from agent_stm.application.memory_manager import (
    MemoryManager,
    StructuredMemoryCollections,
)
from agent_stm.domain.constraint import Constraint
from agent_stm.domain.conversation_summary import ConversationSummary
from agent_stm.domain.decision_log import DecisionLogItem
from agent_stm.domain.exceptions import MemoryNotFoundError
from agent_stm.domain.open_question import OpenQuestion
from agent_stm.domain.temporary_fact import TemporaryFact
from agent_stm.domain.tool_execution_group import ToolExecutionGroup
from agent_stm.domain.tool_state import ToolState
from tests.helpers import (
    NOW,
    InMemoryRepository,
    make_memory,
    make_message,
    make_task,
    make_task_state,
)


class MemoryManagerTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.repository = InMemoryRepository()
        self.manager = MemoryManager(self.repository)

    async def test_initialize_normalizes_id_and_persists_defaults(self) -> None:
        before = datetime.now(UTC)
        memory = await self.manager.initialize("  session-1  ")
        after = datetime.now(UTC)

        self.assertEqual(memory.session_id, "session-1")
        self.assertEqual(memory.revision, 0)
        self.assertEqual(memory.recent_messages, [])
        self.assertGreaterEqual(memory.last_updated_at, before)
        self.assertLessEqual(memory.last_updated_at, after)
        self.assertIn("session-1", self.repository.memories)

    async def test_public_methods_reject_blank_session_id(self) -> None:
        operations = (
            self.manager.initialize(" "),
            self.manager.load(" "),
            self.manager.pre_reasoning_update(" ", make_message("m-1")),
            self.manager.post_reasoning_update(
                " ",
                make_message("m-2", role="assistant"),
            ),
            self.manager.reset(" "),
            self.manager.delete(" "),
        )
        for operation in operations:
            with (
                self.subTest(operation=operation),
                self.assertRaisesRegex(ValueError, "session_id"),
            ):
                await operation

    async def test_load_normalizes_session_id(self) -> None:
        self.repository.memories["session-1"] = make_memory()

        memory = await self.manager.load(" session-1 ")

        self.assertEqual(memory.session_id, "session-1")
        self.assertEqual(self.repository.load_calls, ["session-1"])

    async def test_save_updates_timestamp_and_revision(self) -> None:
        old = make_memory(revision=2)
        self.repository.memories[old.session_id] = old

        saved = await self.manager.save(old)

        self.assertEqual(saved.revision, 3)
        self.assertGreater(saved.last_updated_at, NOW)
        _, expected_revision = self.repository.save_calls[-1]
        self.assertEqual(expected_revision, 2)

    async def test_pre_reasoning_applies_all_updates(self) -> None:
        await self.manager.initialize("session-1")
        task = make_task()
        state = make_task_state()
        constraint = Constraint(
            constraint_id="constraint-1",
            text="Budget must stay below 50",
            source="user",
            created_at=NOW,
        )
        fact = TemporaryFact(
            fact_id="fact-1",
            key="travellers",
            value=2,
            value_type="number",
            source="user",
            created_at=NOW,
        )
        question = OpenQuestion(
            question_id="question-1",
            question="Visit Kyoto?",
            asked_at=NOW,
        )

        updated = await self.manager.pre_reasoning_update(
            "session-1",
            make_message("message-1"),
            user_goal="Plan a trip",
            current_task=task,
            task_state=state,
            constraint_updates=(constraint,),
            temporary_fact_updates=(fact,),
            open_question_updates=(question,),
        )

        self.assertEqual(updated.revision, 1)
        self.assertEqual(updated.user_goal, "Plan a trip")
        self.assertEqual(updated.current_task, task)
        self.assertEqual(updated.task_state, state)
        self.assertEqual(updated.recent_messages, [make_message("message-1")])
        self.assertEqual(updated.constraints, [constraint])
        self.assertEqual(updated.temporary_facts, [fact])
        self.assertEqual(updated.open_questions, [question])

    async def test_pre_reasoning_none_keeps_existing_values(self) -> None:
        memory = make_memory(with_task=True)
        memory.user_goal = "Existing goal"
        self.repository.memories[memory.session_id] = memory

        updated = await self.manager.pre_reasoning_update(
            "session-1",
            make_message("new"),
        )

        self.assertEqual(updated.user_goal, "Existing goal")
        self.assertEqual(updated.current_task, memory.current_task)
        self.assertEqual(updated.task_state, memory.task_state)

    async def test_upsert_replaces_item_and_moves_it_to_most_recent(self) -> None:
        memory = make_memory()
        memory.recent_messages = [
            make_message("old"),
            make_message("replace", content="old content"),
        ]
        self.repository.memories[memory.session_id] = memory

        updated = await self.manager.pre_reasoning_update(
            "session-1",
            make_message("replace", content="new content"),
        )

        self.assertEqual(
            [message.message_id for message in updated.recent_messages],
            ["old", "replace"],
        )
        self.assertEqual(updated.recent_messages[-1].content, "new content")

    async def test_pre_reasoning_keeps_ten_most_recent_messages(self) -> None:
        memory = make_memory()
        memory.recent_messages = [
            make_message(f"message-{index}") for index in range(10)
        ]
        self.repository.memories[memory.session_id] = memory

        updated = await self.manager.pre_reasoning_update(
            "session-1",
            make_message("message-10"),
        )

        self.assertEqual(len(updated.recent_messages), 10)
        self.assertEqual(updated.recent_messages[0].message_id, "message-1")
        self.assertEqual(updated.recent_messages[-1].message_id, "message-10")

    async def test_validation_failure_does_not_save_partial_state(self) -> None:
        memory = make_memory(with_task=True)
        self.repository.memories[memory.session_id] = memory

        with self.assertRaises(ValidationError):
            await self.manager.pre_reasoning_update(
                "session-1",
                make_message("message-1"),
                current_task=make_task("different-task"),
            )

        self.assertEqual(self.repository.save_calls, [])
        stored = self.repository.memories["session-1"]
        self.assertEqual(stored.current_task.task_id, "task-1")
        self.assertEqual(stored.recent_messages, [])

    async def test_post_reasoning_applies_all_updates(self) -> None:
        memory = make_memory(with_task=True)
        self.repository.memories[memory.session_id] = memory
        tool = ToolState(
            tool_call_id="tool-1",
            tool_name="search",
            status="success",
            called_at=NOW,
            completed_at=NOW,
        )
        group = ToolExecutionGroup(
            execution_group_id="group-1",
            tool_call_ids=["tool-1"],
            status="success",
            started_at=NOW,
            completed_at=NOW,
        )
        decision = DecisionLogItem(
            decision_id="decision-1",
            decision="Use option A",
            created_at=NOW,
        )
        summary = ConversationSummary(
            summary_id="summary-1",
            content="Conversation summary",
            created_at=NOW,
        )

        updated = await self.manager.post_reasoning_update(
            "session-1",
            make_message("assistant-1", role="assistant"),
            tool_state_updates=[tool],
            tool_execution_group_updates=[group],
            decision_log_updates=[decision],
            conversation_summary=summary,
        )

        self.assertEqual(updated.revision, 1)
        self.assertEqual(updated.recent_messages[-1].role, "assistant")
        self.assertEqual(updated.tool_state, [tool])
        self.assertEqual(updated.tool_execution_groups, [group])
        self.assertEqual(updated.decision_log, [decision])
        self.assertEqual(updated.conversation_summary, summary)

    async def test_post_reasoning_atomically_replaces_structured_collections(
        self,
    ) -> None:
        memory = make_memory(with_task=True)
        memory.decision_log = [
            DecisionLogItem(
                decision_id="obsolete",
                decision="Obsolete decision",
                created_at=NOW,
            )
        ]
        replacement = DecisionLogItem(
            decision_id="current",
            decision="Current decision",
            created_at=NOW,
        )
        self.repository.memories[memory.session_id] = memory

        updated = await self.manager.post_reasoning_update(
            memory.session_id,
            make_message("assistant-1", role="assistant"),
            structured_collections=StructuredMemoryCollections(
                constraints=(),
                temporary_facts=(),
                open_questions=(),
                decision_log=(replacement,),
            ),
        )

        self.assertEqual(updated.decision_log, [replacement])
        self.assertEqual(updated.constraints, [])
        self.assertEqual(updated.temporary_facts, [])
        self.assertEqual(updated.open_questions, [])

    async def test_post_reasoning_rejects_mixed_collection_modes(self) -> None:
        memory = make_memory(with_task=True)
        self.repository.memories[memory.session_id] = memory
        decision = DecisionLogItem(
            decision_id="decision-1",
            decision="Current decision",
            created_at=NOW,
        )

        with self.assertRaisesRegex(ValueError, "cannot be combined"):
            await self.manager.post_reasoning_update(
                memory.session_id,
                make_message("assistant-1", role="assistant"),
                decision_log_updates=(decision,),
                structured_collections=StructuredMemoryCollections(
                    constraints=(),
                    temporary_facts=(),
                    open_questions=(),
                    decision_log=(),
                ),
            )

    async def test_post_reasoning_bounds_tool_state_to_five(self) -> None:
        memory = make_memory()
        memory.tool_state = [
            ToolState(
                tool_call_id=f"tool-{index}",
                tool_name="search",
                status="success",
                called_at=NOW,
                completed_at=NOW,
            )
            for index in range(5)
        ]
        self.repository.memories[memory.session_id] = memory
        newest = ToolState(
            tool_call_id="tool-5",
            tool_name="search",
            status="success",
            called_at=NOW,
            completed_at=NOW,
        )

        updated = await self.manager.post_reasoning_update(
            "session-1",
            make_message("assistant-1", role="assistant"),
            tool_state_updates=[newest],
        )

        self.assertEqual(
            [tool.tool_call_id for tool in updated.tool_state],
            ["tool-1", "tool-2", "tool-3", "tool-4", "tool-5"],
        )

    async def test_nullable_updates_can_be_explicitly_cleared(self) -> None:
        memory = make_memory(with_task=True)
        memory.user_goal = "Existing goal"
        memory.conversation_summary = ConversationSummary(
            summary_id="summary-1",
            content="Existing summary",
            created_at=NOW,
        )
        self.repository.memories[memory.session_id] = memory

        pre_updated = await self.manager.pre_reasoning_update(
            memory.session_id,
            make_message("user-clear"),
            user_goal=None,
        )
        self.assertIsNone(pre_updated.user_goal)

        post_updated = await self.manager.post_reasoning_update(
            memory.session_id,
            make_message("assistant-clear", role="assistant"),
            current_task=None,
            conversation_summary=None,
        )
        self.assertIsNone(post_updated.current_task)
        self.assertIsNone(post_updated.conversation_summary)
        self.assertIsNone(post_updated.task_state.task_id)

    async def test_reset_replaces_state_but_advances_revision(self) -> None:
        memory = make_memory(revision=4, with_task=True)
        memory.user_goal = "Existing goal"
        memory.recent_messages = [make_message("message-1")]
        self.repository.memories[memory.session_id] = memory

        reset = await self.manager.reset(" session-1 ")

        self.assertEqual(reset.session_id, "session-1")
        self.assertEqual(reset.revision, 5)
        self.assertIsNone(reset.user_goal)
        self.assertIsNone(reset.current_task)
        self.assertEqual(reset.recent_messages, [])
        self.assertEqual(reset.task_state.task_id, None)

    async def test_delete_existing_memory_uses_loaded_revision(self) -> None:
        self.repository.memories["session-1"] = make_memory(revision=3)

        await self.manager.delete(" session-1 ")

        self.assertNotIn("session-1", self.repository.memories)
        self.assertEqual(self.repository.delete_calls, [("session-1", 3)])

    async def test_delete_missing_memory_is_idempotent(self) -> None:
        await self.manager.delete("missing")

        self.assertEqual(self.repository.delete_calls, [])

    async def test_delete_tolerates_disappearance_after_load(self) -> None:
        class DisappearingRepository(InMemoryRepository):
            async def load(self, session_id: str):
                memory = await super().load(session_id)
                del self.memories[session_id]
                return memory

        repository = DisappearingRepository()
        repository.memories["session-1"] = make_memory()

        await MemoryManager(repository).delete("session-1")

        self.assertEqual(repository.delete_calls, [("session-1", 0)])

    async def test_unknown_session_update_raises_not_found(self) -> None:
        with self.assertRaises(MemoryNotFoundError):
            await self.manager.pre_reasoning_update(
                "missing",
                make_message("message-1"),
            )
