"""Tests for real local tool registration and bounded execution."""

import unittest

from agent_tools import ToolRegistry, ToolRuntime
from agent_tools.domain.types import ToolExecutionContext, ToolInvocation
from agent_tools.infrastructure import (
    CalculatorTool,
    CurrentTimeTool,
    UnitConverterTool,
)


class ToolRuntimeTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        registry = ToolRegistry()
        registry.register(CurrentTimeTool())
        registry.register(CalculatorTool())
        registry.register(UnitConverterTool())
        registry.seal()
        self.registry = registry
        self.runtime = ToolRuntime(registry)
        self.context = ToolExecutionContext("session-1", "correlation-1")

    async def test_executes_current_time_tool(self) -> None:
        result = await self.runtime.execute(
            ToolInvocation(
                call_id="call-1",
                tool_name="get_current_time",
                arguments={"timezone": "Asia/Ho_Chi_Minh"},
            ),
            self.context,
        )
        self.assertFalse(result.is_error)
        self.assertEqual(result.tool_name, "get_current_time")
        self.assertIn("iso_datetime", result.to_model_output())

    async def test_unknown_tool_becomes_model_readable_error(self) -> None:
        result = await self.runtime.execute(
            ToolInvocation("call-1", "missing_tool", {}),
            self.context,
        )
        self.assertTrue(result.is_error)
        self.assertEqual(result.error_type, "ToolNotFoundError")

    async def test_invalid_timezone_is_bounded_error(self) -> None:
        result = await self.runtime.execute(
            ToolInvocation(
                "call-1",
                "get_current_time",
                {"timezone": "Not/AZone"},
            ),
            self.context,
        )
        self.assertTrue(result.is_error)
        self.assertEqual(result.error_type, "ValueError")

    async def test_executes_safe_calculator(self) -> None:
        result = await self.runtime.execute(
            ToolInvocation(
                "call-calculate",
                "calculate",
                {"expression": "(125 * 8 + 40) / 4"},
            ),
            self.context,
        )

        self.assertFalse(result.is_error)
        self.assertEqual(result.output["result"], 260.0)  # type: ignore[index]

    async def test_calculator_rejects_code_execution(self) -> None:
        result = await self.runtime.execute(
            ToolInvocation(
                "call-calculate",
                "calculate",
                {"expression": "__import__('os').getcwd()"},
            ),
            self.context,
        )

        self.assertTrue(result.is_error)
        self.assertEqual(result.error_type, "ValueError")

    async def test_executes_unit_conversion(self) -> None:
        result = await self.runtime.execute(
            ToolInvocation(
                "call-convert",
                "convert_units",
                {"value": 10.0, "from_unit": "km", "to_unit": "mi"},
            ),
            self.context,
        )

        self.assertFalse(result.is_error)
        output = result.output
        self.assertIsInstance(output, dict)
        assert isinstance(output, dict)
        self.assertAlmostEqual(float(output["result"]), 6.213711922, places=6)

    async def test_unit_conversion_rejects_incompatible_dimensions(self) -> None:
        result = await self.runtime.execute(
            ToolInvocation(
                "call-convert",
                "convert_units",
                {"value": 10.0, "from_unit": "kg", "to_unit": "km"},
            ),
            self.context,
        )

        self.assertTrue(result.is_error)
        self.assertEqual(result.error_type, "ValueError")

    async def test_executes_three_read_only_tools_as_one_group(self) -> None:
        results = await self.runtime.execute_group(
            (
                ToolInvocation(
                    "call-time",
                    "get_current_time",
                    {"timezone": "Asia/Ho_Chi_Minh"},
                ),
                ToolInvocation(
                    "call-calculate",
                    "calculate",
                    {"expression": "12 * 8"},
                ),
                ToolInvocation(
                    "call-convert",
                    "convert_units",
                    {"value": 10.0, "from_unit": "km", "to_unit": "mi"},
                ),
            ),
            self.context,
        )

        self.assertEqual(len(results), 3)
        self.assertEqual(
            [result.tool_name for result in results],
            ["get_current_time", "calculate", "convert_units"],
        )
        self.assertTrue(all(not result.is_error for result in results))
        self.assertEqual(
            [definition.name for definition in self.registry.definitions()],
            ["get_current_time", "calculate", "convert_units"],
        )
