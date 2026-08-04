"""Real read-only tool returning the current time in an IANA timezone."""

from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field

from agent_tools.domain.types import (
    JSONValue,
    ToolDefinition,
    ToolExecutionContext,
    ToolInvocation,
)


class _CurrentTimeArguments(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    timezone: str = Field(min_length=1, max_length=100)


class CurrentTimeTool:
    @property
    def definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="get_current_time",
            description=(
                "Return the current date, time, and UTC offset for one valid "
                "IANA timezone such as Asia/Ho_Chi_Minh."
            ),
            input_schema={
                "type": "object",
                "properties": {
                    "timezone": {
                        "type": "string",
                        "description": "IANA timezone, for example Asia/Ho_Chi_Minh",
                    }
                },
                "required": ["timezone"],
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
        arguments = _CurrentTimeArguments.model_validate(invocation.arguments)
        try:
            timezone = ZoneInfo(arguments.timezone)
        except ZoneInfoNotFoundError as error:
            raise ValueError("Unknown IANA timezone") from error
        current = datetime.now(timezone)
        return {
            "ok": True,
            "timezone": arguments.timezone,
            "iso_datetime": current.isoformat(),
            "utc_offset": current.strftime("%z"),
        }

    def summarize(self, output: JSONValue) -> str:
        if not isinstance(output, dict):
            raise TypeError("Current time output must be an object")
        timezone = output.get("timezone")
        timestamp = output.get("iso_datetime")
        return f"Current time in {timezone} is {timestamp}"
