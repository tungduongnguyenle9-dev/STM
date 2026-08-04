"""Safe arithmetic-expression tool without dynamic code execution."""

import ast
import math
import operator
from collections.abc import Callable

from pydantic import BaseModel, ConfigDict, Field

from agent_tools.domain.types import (
    JSONValue,
    ToolDefinition,
    ToolExecutionContext,
    ToolInvocation,
)

_BinaryOperator = Callable[[float | int, float | int], float | int]
_BINARY_OPERATORS: dict[type[ast.operator], _BinaryOperator] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
_UNARY_OPERATORS: dict[
    type[ast.unaryop], Callable[[float | int], float | int]
] = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}
_MAX_ABSOLUTE_VALUE = 1e100


class _CalculatorArguments(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, strict=True)

    expression: str = Field(min_length=1, max_length=200)


class CalculatorTool:
    @property
    def definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="calculate",
            description=(
                "Safely evaluate one arithmetic expression using numbers, "
                "parentheses, +, -, *, /, //, %, and **."
            ),
            input_schema={
                "type": "object",
                "properties": {
                    "expression": {
                        "type": "string",
                        "description": (
                            "Arithmetic expression, for example (125*8+40)/4"
                        ),
                    }
                },
                "required": ["expression"],
                "additionalProperties": False,
            },
            side_effect="none",
            timeout_seconds=5.0,
        )

    async def execute(
        self,
        invocation: ToolInvocation,
        context: ToolExecutionContext,
    ) -> JSONValue:
        del context
        arguments = _CalculatorArguments.model_validate(invocation.arguments)
        try:
            parsed = ast.parse(arguments.expression, mode="eval")
        except SyntaxError as error:
            raise ValueError("Invalid arithmetic expression") from error
        if sum(1 for _ in ast.walk(parsed)) > 64:
            raise ValueError("Arithmetic expression is too complex")
        result = self._evaluate(parsed.body)
        return {
            "ok": True,
            "expression": arguments.expression,
            "result": result,
        }

    def summarize(self, output: JSONValue) -> str:
        if not isinstance(output, dict):
            raise TypeError("Calculator output must be an object")
        return f"{output.get('expression')} = {output.get('result')}"

    @classmethod
    def _evaluate(cls, node: ast.expr) -> int | float:
        if isinstance(node, ast.Constant):
            value = node.value
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError("Only real numeric literals are supported")
            return cls._validate_result(value)
        if isinstance(node, ast.UnaryOp):
            unary_operation = _UNARY_OPERATORS.get(type(node.op))
            if unary_operation is None:
                raise ValueError("Unsupported unary operator")
            return cls._validate_result(
                unary_operation(cls._evaluate(node.operand))
            )
        if isinstance(node, ast.BinOp):
            binary_operation = _BINARY_OPERATORS.get(type(node.op))
            if binary_operation is None:
                raise ValueError("Unsupported binary operator")
            left = cls._evaluate(node.left)
            right = cls._evaluate(node.right)
            if isinstance(node.op, ast.Pow) and abs(right) > 100:
                raise ValueError("Exponent is too large")
            try:
                return cls._validate_result(binary_operation(left, right))
            except (OverflowError, ZeroDivisionError) as error:
                raise ValueError("Arithmetic operation is undefined") from error
        raise ValueError("Expression contains unsupported syntax")

    @staticmethod
    def _validate_result(value: int | float) -> int | float:
        if isinstance(value, complex):
            raise ValueError("Complex results are not supported")
        if not math.isfinite(value) or abs(value) > _MAX_ABSOLUTE_VALUE:
            raise ValueError("Arithmetic result is outside the supported range")
        return value
