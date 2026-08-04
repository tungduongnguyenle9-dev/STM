"""Opt-in end-to-end OpenAI plus Redis structured-memory test."""

import os
import unittest
from contextlib import suppress
from uuid import uuid4

from agent_orchestration import RunTurnCommand
from agent_platform.bootstrap.factory import PlatformFactory
from agent_platform.configuration.environment import EnvironmentPlatformConfigLoader
from agent_stm.domain.exceptions import MemoryNotFoundError


@unittest.skipUnless(
    os.getenv("RUN_PLATFORM_INTEGRATION_TESTS", "false").lower() == "true"
    and bool(os.getenv("OPENAI_API_KEY"))
    and bool(os.getenv("REDIS_HOST") or os.getenv("REDIS_URL")),
    "Enable platform integration tests with OpenAI and Redis credentials",
)
class PlatformMemoryIntegrationTests(unittest.IsolatedAsyncioTestCase):
    async def test_executes_three_tools_in_one_real_openai_group(self) -> None:
        session_id = f"integration-tool-group-{uuid4().hex}"
        platform = await PlatformFactory().create(
            EnvironmentPlatformConfigLoader().load()
        )
        try:
            result = await platform.agent_runner.run_turn(
                RunTurnCommand(
                    session_id=session_id,
                    user_input=(
                        "Call all three tools in one parallel tool-calling round: "
                        "get the current time for Asia/Ho_Chi_Minh, calculate "
                        "(125 * 8 + 40) / 4, and convert 10 km to mi. Use the "
                        "tool results in your final answer."
                    ),
                )
            )

            self.assertEqual(len(result.tool_results), 3)
            self.assertEqual(
                {tool_result.tool_name for tool_result in result.tool_results},
                {"get_current_time", "calculate", "convert_units"},
            )
            self.assertTrue(
                all(not tool_result.is_error for tool_result in result.tool_results)
            )
            memory = await platform.stm.memory_manager.load(session_id)
            groups = [
                group
                for group in memory.tool_execution_groups
                if len(group.tool_call_ids) == 3
            ]
            self.assertEqual(len(groups), 1)
            self.assertEqual(groups[0].status, "success")
            self.assertEqual(
                {
                    state.tool_name
                    for state in memory.tool_state
                    if state.execution_group_id == groups[0].execution_group_id
                },
                {"get_current_time", "calculate", "convert_units"},
            )
        finally:
            with suppress(MemoryNotFoundError):
                await platform.stm.memory_manager.delete(session_id)
            await platform.close()

    async def test_extracts_conversation_state_into_redis(self) -> None:
        session_id = f"integration-memory-{uuid4().hex}"
        platform = await PlatformFactory().create(
            EnvironmentPlatformConfigLoader().load()
        )
        try:
            await platform.agent_runner.run_turn(
                RunTurnCommand(
                    session_id=session_id,
                    user_input=(
                        "Tôi tên là Dương. Tôi muốn bay từ Hà Nội đến Thành phố "
                        "Hồ Chí Minh ngày 16/08/2026. Tôi chưa chọn loại vé, số "
                        "hành khách và hành lý ký gửi."
                    ),
                )
            )
            memory = await platform.stm.memory_manager.load(session_id)
            self.assertIsNotNone(memory.user_goal)
            self.assertIsNotNone(memory.current_task)
            self.assertEqual(memory.task_state.status, "waiting")
            active_facts = {
                fact.key: fact.value
                for fact in memory.temporary_facts
                if str(fact.status) == "active"
            }
            self.assertIn("user_name", active_facts)
            self.assertIn("origin", active_facts)
            self.assertIn("destination", active_facts)
            self.assertIn("travel_date", active_facts)
            self.assertTrue(
                any(
                    str(question.status) == "open"
                    for question in memory.open_questions
                )
            )
            self.assertIsNotNone(memory.conversation_summary)
        finally:
            with suppress(MemoryNotFoundError):
                await platform.stm.memory_manager.delete(session_id)
            await platform.close()
