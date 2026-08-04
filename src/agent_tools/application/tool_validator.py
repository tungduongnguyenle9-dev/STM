"""Validate tool input against JSON schemas before execution."""

import logging
from collections.abc import Mapping
from typing import Any

from agent_tools.domain.types import ToolDefinition, ToolInvocation

logger = logging.getLogger(__name__)


class ToolInputValidationError(ValueError):
    """Raised when tool input fails validation."""

    pass


class ToolInputValidator:
    """Validate tool arguments against their schemas (fail-fast approach)."""

    @staticmethod
    def validate(
        invocation: ToolInvocation,
        definition: ToolDefinition,
    ) -> None:
        """Validate tool invocation against its JSON schema definition.

        Args:
            invocation: The tool call to validate
            definition: The tool's schema definition

        Raises:
            ToolInputValidationError: If validation fails
        """
        schema = definition.input_schema
        args = invocation.arguments

        # Check for required properties
        required = schema.get("required", [])
        for prop in required:
            if prop not in args:
                raise ToolInputValidationError(
                    f"{definition.name}: Missing required argument '{prop}'"
                )

        properties = schema.get("properties", {})

        # Validate each provided argument
        for arg_name, arg_value in args.items():
            if arg_name not in properties:
                raise ToolInputValidationError(
                    f"{definition.name}: Unknown argument '{arg_name}'. "
                    f"Allowed: {list(properties.keys())}"
                )

            prop_schema = properties[arg_name]
            ToolInputValidator._validate_type(
                definition.name, arg_name, arg_value, prop_schema
            )

    @staticmethod
    def _validate_type(
        tool_name: str,
        arg_name: str,
        value: Any,
        schema: Mapping[str, Any],
    ) -> None:
        """Validate a single argument against its schema type."""
        expected_type = schema.get("type")

        if expected_type is None:
            return

        if expected_type == "string":
            if not isinstance(value, str):
                raise ToolInputValidationError(
                    f"{tool_name}: '{arg_name}' must be string, "
                    f"got {type(value).__name__}"
                )
            min_length = schema.get("minLength", 0)
            max_length = schema.get("maxLength")
            if len(value) < min_length:
                raise ToolInputValidationError(
                    f"{tool_name}: '{arg_name}' must be at least {min_length} "
                    f"characters, got {len(value)}"
                )
            if max_length is not None and len(value) > max_length:
                raise ToolInputValidationError(
                    f"{tool_name}: '{arg_name}' must be at most {max_length} "
                    f"characters, got {len(value)}"
                )
            # Check enum constraints
            enum_values = schema.get("enum")
            if enum_values is not None and value not in enum_values:
                raise ToolInputValidationError(
                    f"{tool_name}: '{arg_name}' must be one of {enum_values}, "
                    f"got '{value}'"
                )

        elif expected_type == "number":
            if not isinstance(value, (int, float)):
                raise ToolInputValidationError(
                    f"{tool_name}: '{arg_name}' must be number, "
                    f"got {type(value).__name__}"
                )
            minimum = schema.get("minimum")
            maximum = schema.get("maximum")
            if minimum is not None and value < minimum:
                raise ToolInputValidationError(
                    f"{tool_name}: '{arg_name}' must be >= {minimum}, got {value}"
                )
            if maximum is not None and value > maximum:
                raise ToolInputValidationError(
                    f"{tool_name}: '{arg_name}' must be <= {maximum}, got {value}"
                )

        elif expected_type == "integer":
            if not isinstance(value, int) or isinstance(value, bool):
                raise ToolInputValidationError(
                    f"{tool_name}: '{arg_name}' must be integer, "
                    f"got {type(value).__name__}"
                )

        elif expected_type == "boolean":
            if not isinstance(value, bool):
                raise ToolInputValidationError(
                    f"{tool_name}: '{arg_name}' must be boolean, "
                    f"got {type(value).__name__}"
                )

        elif expected_type == "array":
            if not isinstance(value, list):
                raise ToolInputValidationError(
                    f"{tool_name}: '{arg_name}' must be array, "
                    f"got {type(value).__name__}"
                )

        elif expected_type == "object":
            if not isinstance(value, dict):
                raise ToolInputValidationError(
                    f"{tool_name}: '{arg_name}' must be object, "
                    f"got {type(value).__name__}"
                )

    @staticmethod
    def describe_schema(definition: ToolDefinition) -> str:
        """Generate a human-readable schema description."""
        schema = definition.input_schema
        props = schema.get("properties", {})
        required = schema.get("required", [])

        lines = [f"Tool: {definition.name}"]
        lines.append(f"Description: {definition.description}")
        lines.append("Parameters:")

        for prop_name, prop_schema in props.items():
            prop_type = prop_schema.get("type", "unknown")
            is_required = " (required)" if prop_name in required else ""
            prop_desc = prop_schema.get("description", "")
            lines.append(f"  - {prop_name}: {prop_type}{is_required}")
            if prop_desc:
                lines.append(f"    {prop_desc}")

        return "\n".join(lines)
