"""Deterministic length, mass, and temperature conversion tool."""

import math
from typing import Literal

from pydantic import BaseModel, ConfigDict

from agent_tools.domain.types import (
    JSONValue,
    ToolDefinition,
    ToolExecutionContext,
    ToolInvocation,
)

Unit = Literal[
    "mm",
    "cm",
    "m",
    "km",
    "in",
    "ft",
    "yd",
    "mi",
    "mg",
    "g",
    "kg",
    "oz",
    "lb",
    "celsius",
    "fahrenheit",
    "kelvin",
]

_LENGTH_TO_METERS = {
    "mm": 0.001,
    "cm": 0.01,
    "m": 1.0,
    "km": 1000.0,
    "in": 0.0254,
    "ft": 0.3048,
    "yd": 0.9144,
    "mi": 1609.344,
}
_MASS_TO_GRAMS = {
    "mg": 0.001,
    "g": 1.0,
    "kg": 1000.0,
    "oz": 28.349523125,
    "lb": 453.59237,
}
_TEMPERATURE_UNITS = ("celsius", "fahrenheit", "kelvin")
_TEMPERATURE_UNIT_SET = frozenset(_TEMPERATURE_UNITS)
_SUPPORTED_UNITS = tuple(
    [*_LENGTH_TO_METERS, *_MASS_TO_GRAMS, *_TEMPERATURE_UNITS]
)


class _UnitConversionArguments(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, strict=True)

    value: float | int
    from_unit: Unit
    to_unit: Unit


class UnitConverterTool:
    @property
    def definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="convert_units",
            description=(
                "Convert a finite value between compatible length, mass, or "
                "temperature units."
            ),
            input_schema={
                "type": "object",
                "properties": {
                    "value": {
                        "type": "number",
                        "description": "Finite numeric value to convert",
                    },
                    "from_unit": {
                        "type": "string",
                        "enum": list(_SUPPORTED_UNITS),
                        "description": "Source unit",
                    },
                    "to_unit": {
                        "type": "string",
                        "enum": list(_SUPPORTED_UNITS),
                        "description": "Target unit",
                    },
                },
                "required": ["value", "from_unit", "to_unit"],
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
        arguments = _UnitConversionArguments.model_validate(invocation.arguments)
        value = float(arguments.value)
        if not math.isfinite(value):
            raise ValueError("Conversion value must be finite")
        result = self._convert(
            value,
            arguments.from_unit,
            arguments.to_unit,
        )
        return {
            "ok": True,
            "input_value": value,
            "from_unit": arguments.from_unit,
            "to_unit": arguments.to_unit,
            "result": result,
        }

    def summarize(self, output: JSONValue) -> str:
        if not isinstance(output, dict):
            raise TypeError("Unit conversion output must be an object")
        return (
            f"{output.get('input_value')} {output.get('from_unit')} = "
            f"{output.get('result')} {output.get('to_unit')}"
        )

    @staticmethod
    def _convert(value: float, from_unit: Unit, to_unit: Unit) -> float:
        if from_unit in _LENGTH_TO_METERS and to_unit in _LENGTH_TO_METERS:
            result = value * _LENGTH_TO_METERS[from_unit] / _LENGTH_TO_METERS[to_unit]
        elif from_unit in _MASS_TO_GRAMS and to_unit in _MASS_TO_GRAMS:
            result = value * _MASS_TO_GRAMS[from_unit] / _MASS_TO_GRAMS[to_unit]
        elif (
            from_unit in _TEMPERATURE_UNIT_SET
            and to_unit in _TEMPERATURE_UNIT_SET
        ):
            kelvin = UnitConverterTool._to_kelvin(value, from_unit)
            if kelvin < 0:
                raise ValueError("Temperature cannot be below absolute zero")
            result = UnitConverterTool._from_kelvin(kelvin, to_unit)
        else:
            raise ValueError("Source and target units must have the same dimension")
        if not math.isfinite(result):
            raise ValueError("Conversion result is outside the supported range")
        return result

    @staticmethod
    def _to_kelvin(value: float, unit: Unit) -> float:
        if unit == "kelvin":
            return value
        if unit == "celsius":
            return value + 273.15
        if unit == "fahrenheit":
            return (value - 32) * 5 / 9 + 273.15
        raise ValueError("Unsupported temperature unit")

    @staticmethod
    def _from_kelvin(value: float, unit: Unit) -> float:
        if unit == "kelvin":
            return value
        if unit == "celsius":
            return value - 273.15
        if unit == "fahrenheit":
            return (value - 273.15) * 9 / 5 + 32
        raise ValueError("Unsupported temperature unit")
