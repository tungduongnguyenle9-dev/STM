"""End-to-end unit test for one model/tool/STM turn."""

import json
import unittest

from agent_llm.application.llm_service import LLMService
from agent_llm.domain.types import (
    LLMRequest,
    LLMResponse,
    LLMToolCall,
    LLMToolOutput,
    TokenUsage,
)
from agent_orchestration import AgentRunner, RunTurnCommand
from agent_stm.application.memory_manager import MemoryManager
from agent_tools import ToolRegistry, ToolRuntime
from agent_tools.infrastructure import (
    CalculatorTool,
    CurrentTimeTool,
    UnitConverterTool,
)
from tests.helpers import InMemoryRepository


class ScriptedProvider:
    name = "scripted"

    def __init__(self) -> None:
        self.requests: list[LLMRequest] = []
        self.outputs: list[tuple[LLMToolOutput, ...]] = []

    async def generate(self, request: LLMRequest) -> LLMResponse:
        self.requests.append(request)
        if request.structured_output is not None:
            return LLMResponse(
                response_id="response-memory",
                provider=self.name,
                model="scripted-model",
                output_text=json.dumps(
                    {
                        "user_goal": "Get the current time in Ho Chi Minh City",
                        "task": {
                            "title": "Get current time",
                            "description": None,
                            "status": "completed",
                            "status_reason": None,
                            "completed_steps": ["Read current time"],
                            "pending_steps": [],
                            "current_step": None,
                            "starts_new_task": False,
                        },
                        "facts": [],
                        "questions": [],
                        "constraints": [],
                        "decisions": [],
                        "conversation_summary": (
                            "The user requested the current time in Ho Chi Minh City."
                        ),
                    }
                ),
                tool_calls=(),
                finish_reason="completed",
            )
        return LLMResponse(
            response_id="response-1",
            provider=self.name,
            model="scripted-model",
            output_text=None,
            tool_calls=(
                LLMToolCall(
                    call_id="call-1",
                    name="get_current_time",
                    arguments={"timezone": "Asia/Ho_Chi_Minh"},
                ),
            ),
            finish_reason="tool_calls",
            usage=TokenUsage(10, 5, 15),
        )

    async def continue_with_tool_outputs(
        self,
        previous_response: LLMResponse,
        tool_outputs: tuple[LLMToolOutput, ...],
    ) -> LLMResponse:
        del previous_response
        self.outputs.append(tool_outputs)
        return LLMResponse(
            response_id="response-2",
            provider=self.name,
            model="scripted-model",
            output_text="The tool returned the current time.",
            tool_calls=(),
            finish_reason="completed",
            usage=TokenUsage(20, 10, 30),
        )


class AgentRunnerTests(unittest.IsolatedAsyncioTestCase):
    async def test_runs_real_tool_and_projects_result_to_stm(self) -> None:
        repository = InMemoryRepository()
        provider = ScriptedProvider()
        registry = ToolRegistry()
        registry.register(CurrentTimeTool())
        registry.seal()
        runner = AgentRunner(
            llm_service=LLMService(provider),
            tool_runtime=ToolRuntime(registry),
            memory_manager=MemoryManager(repository),
        )

        result = await runner.run_turn(
            RunTurnCommand(
                session_id="session-agent-1",
                user_input="What time is it in Ho Chi Minh City?",
            )
        )

        self.assertEqual(result.response, "The tool returned the current time.")
        self.assertEqual(result.memory_revision, 2)
        self.assertEqual(result.usage.total_tokens, 45)
        self.assertEqual(len(result.tool_results), 1)
        self.assertEqual(provider.outputs[0][0].call_id, "call-1")
        memory = repository.memories["session-agent-1"]
        self.assertEqual(len(memory.recent_messages), 2)
        self.assertEqual(memory.tool_state[0].tool_name, "get_current_time")
        self.assertEqual(memory.tool_execution_groups[0].status, "success")
        self.assertEqual(memory.user_goal, "Get the current time in Ho Chi Minh City")
        self.assertEqual(memory.task_state.status, "completed")

    async def test_runs_three_read_only_tools_in_one_execution_group(self) -> None:
        class GroupedToolProvider(ScriptedProvider):
            async def generate(self, request: LLMRequest) -> LLMResponse:
                if request.structured_output is not None:
                    return await super().generate(request)
                self.requests.append(request)
                return LLMResponse(
                    response_id="response-group",
                    provider=self.name,
                    model="scripted-model",
                    output_text=None,
                    tool_calls=(
                        LLMToolCall(
                            call_id="call-time",
                            name="get_current_time",
                            arguments={"timezone": "Asia/Ho_Chi_Minh"},
                        ),
                        LLMToolCall(
                            call_id="call-calculate",
                            name="calculate",
                            arguments={"expression": "(125 * 8 + 40) / 4"},
                        ),
                        LLMToolCall(
                            call_id="call-convert",
                            name="convert_units",
                            arguments={
                                "value": 10,
                                "from_unit": "km",
                                "to_unit": "mi",
                            },
                        ),
                    ),
                    finish_reason="tool_calls",
                )

        repository = InMemoryRepository()
        provider = GroupedToolProvider()
        registry = ToolRegistry()
        registry.register(CurrentTimeTool())
        registry.register(CalculatorTool())
        registry.register(UnitConverterTool())
        registry.seal()
        runner = AgentRunner(
            llm_service=LLMService(provider),
            tool_runtime=ToolRuntime(registry),
            memory_manager=MemoryManager(repository),
        )

        result = await runner.run_turn(
            RunTurnCommand(
                session_id="session-agent-group",
                user_input="Run the time, calculation, and conversion tools together.",
            )
        )

        self.assertEqual(len(result.tool_results), 3)
        self.assertEqual(
            {tool_result.tool_name for tool_result in result.tool_results},
            {"get_current_time", "calculate", "convert_units"},
        )
        self.assertEqual(len(provider.outputs), 1)
        self.assertEqual(len(provider.outputs[0]), 3)
        memory = repository.memories["session-agent-group"]
        self.assertEqual(len(memory.tool_execution_groups), 1)
        self.assertEqual(
            memory.tool_execution_groups[0].tool_call_ids,
            ["call-time", "call-calculate", "call-convert"],
        )
        self.assertEqual(memory.tool_execution_groups[0].status, "success")
        self.assertEqual(len(memory.tool_state), 3)

    async def test_extracts_goal_facts_and_open_questions_across_turns(self) -> None:
        class FlightProvider:
            name = "scripted"

            def __init__(self) -> None:
                self.turn = 0
                self.extraction = 0

            async def generate(self, request: LLMRequest) -> LLMResponse:
                if request.structured_output is not None:
                    self.extraction += 1
                    first = self.extraction == 1
                    projection = {
                        "user_goal": (
                            "Find a flight from Hanoi to Ho Chi Minh City on "
                            "2026-08-16"
                        ),
                        "task": {
                            "title": "Collect flight search requirements",
                            "description": "Prepare inputs needed to search flights",
                            "status": "waiting",
                            "status_reason": "Waiting for remaining trip details",
                            "completed_steps": [],
                            "pending_steps": ["Collect remaining trip details"],
                            "current_step": "Collect remaining trip details",
                            "starts_new_task": False,
                        },
                        "facts": [
                            {
                                "key": "user_name",
                                "value": "Dương",
                                "scope": "session",
                                "source": "user",
                                "source_message_id": None,
                            },
                            {
                                "key": "destination",
                                "value": "Ho Chi Minh City",
                                "scope": "task",
                                "source": "user",
                                "source_message_id": None,
                            },
                            {
                                "key": "travel_date",
                                "value": "2026-08-16",
                                "scope": "task",
                                "source": "user",
                                "source_message_id": None,
                            },
                            *(
                                []
                                if first
                                else [
                                    {
                                        "key": "origin",
                                        "value": "Hanoi",
                                        "scope": "task",
                                        "source": "user",
                                        "source_message_id": None,
                                    }
                                ]
                            ),
                        ],
                        "questions": [
                            {
                                "question_id": None,
                                "question": "Is the ticket one-way or round-trip?",
                                "status": "open",
                                "answer": None,
                                "priority": "high",
                                "asked_in_message_id": None,
                                "answered_by_message_id": None,
                            },
                            {
                                "question_id": None,
                                "question": "How many passengers are traveling?",
                                "status": "open",
                                "answer": None,
                                "priority": "high",
                                "asked_in_message_id": None,
                                "answered_by_message_id": None,
                            },
                            {
                                "question_id": None,
                                "question": "Is checked baggage required?",
                                "status": "open",
                                "answer": None,
                                "priority": "medium",
                                "asked_in_message_id": None,
                                "answered_by_message_id": None,
                            },
                        ],
                        "constraints": [],
                        "decisions": [],
                        "conversation_summary": (
                            "Dương plans to fly from Hanoi to Ho Chi Minh City "
                            "on 2026-08-16 and still needs to specify ticket type, "
                            "passengers, and baggage."
                        ),
                    }
                    return LLMResponse(
                        response_id=f"memory-{self.extraction}",
                        provider=self.name,
                        model="scripted-model",
                        output_text=json.dumps(projection),
                        tool_calls=(),
                        finish_reason="completed",
                    )
                self.turn += 1
                text = (
                    "Where are you departing from, and what year?"
                    if self.turn == 1
                    else "Do you need one-way or round-trip, and how many passengers?"
                )
                return LLMResponse(
                    response_id=f"turn-{self.turn}",
                    provider=self.name,
                    model="scripted-model",
                    output_text=text,
                    tool_calls=(),
                    finish_reason="completed",
                )

            async def continue_with_tool_outputs(
                self,
                previous_response: LLMResponse,
                tool_outputs: tuple[LLMToolOutput, ...],
            ) -> LLMResponse:
                del previous_response, tool_outputs
                raise AssertionError("not expected")

        repository = InMemoryRepository()
        registry = ToolRegistry()
        registry.seal()
        runner = AgentRunner(
            llm_service=LLMService(FlightProvider()),
            tool_runtime=ToolRuntime(registry),
            memory_manager=MemoryManager(repository),
        )

        await runner.run_turn(
            RunTurnCommand(
                session_id="flight-session",
                user_input=(
                    "Tao tên là Dương, tao muốn bay đến thành phố Hồ Chí Minh "
                    "ngày 16/8"
                ),
            )
        )
        await runner.run_turn(
            RunTurnCommand(
                session_id="flight-session",
                user_input="1. Hà Nội\n2. 2026",
            )
        )

        memory = repository.memories["flight-session"]
        self.assertEqual(memory.revision, 4)
        self.assertIn("Hanoi", memory.user_goal or "")
        self.assertIsNotNone(memory.current_task)
        self.assertEqual(memory.task_state.status, "waiting")
        active_facts = {
            fact.key: fact.value
            for fact in memory.temporary_facts
            if str(fact.status) == "active"
        }
        self.assertEqual(active_facts["user_name"], "Dương")
        self.assertEqual(active_facts["origin"], "Hanoi")
        self.assertEqual(active_facts["destination"], "Ho Chi Minh City")
        self.assertEqual(active_facts["travel_date"], "2026-08-16")
        self.assertEqual(
            {question.status for question in memory.open_questions},
            {"open"},
        )
        self.assertEqual(len(memory.open_questions), 3)
        self.assertIsNotNone(memory.conversation_summary)
