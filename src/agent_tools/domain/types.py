"""Domain values for application-managed tool execution."""

import json
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal, TypeAlias

JSONScalar: TypeAlias = str | int | float | bool | None
JSONValue: TypeAlias = JSONScalar | list["JSONValue"] | dict[str, "JSONValue"]
SideEffect = Literal["none", "reversible", "irreversible"]


@dataclass(frozen=True, slots=True)
class ToolDefinition:
    name: str
    description: str
    input_schema: Mapping[str, Any]
    timeout_seconds: float | None = None
    side_effect: SideEffect = "none"
    requires_approval: bool = False

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("Tool name must be non-empty")
        if not self.description.strip():
            raise ValueError("Tool description must be non-empty")
        if self.timeout_seconds is not None and not (
            0.1 <= self.timeout_seconds <= 600
        ):
            raise ValueError("Tool timeout must be between 0.1 and 600 seconds")

    @property
    def read_only(self) -> bool:
        return self.side_effect == "none"


@dataclass(frozen=True, slots=True)
class ToolInvocation:
    call_id: str
    tool_name: str
    arguments: Mapping[str, Any]


@dataclass(frozen=True, slots=True)
class ToolExecutionContext:
    session_id: str
    correlation_id: str


@dataclass(frozen=True, slots=True)
class ToolResult:
    call_id: str
    tool_name: str
    output: JSONValue
    summary: str
    is_error: bool
    called_at: datetime
    completed_at: datetime
    error_type: str | None = None

    def to_model_output(self) -> str:
        return json.dumps(
            self.output,
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":"),
        )
