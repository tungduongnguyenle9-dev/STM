"""Domain model for a typed temporary fact."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, ValidationInfo, field_validator

from .enums import FactStatus, FactValueType
from .types import MemoryValue


class TemporaryFact(BaseModel):
    """A typed fact relevant to the current session or task."""

    fact_id: str

    key: str = Field(max_length=200)
    value: MemoryValue
    value_type: FactValueType

    status: FactStatus = FactStatus.ACTIVE

    source: Literal["user", "tool", "open_question", "agent_inferred"]

    source_message_id: str | None = None
    source_tool_call_id: str | None = None
    source_question_id: str | None = None

    related_task_id: str | None = None

    created_at: datetime
    updated_at: datetime | None = None
    expires_at: datetime | None = None

    supersedes_fact_id: str | None = None

    @field_validator("value_type")
    @classmethod
    def validate_value_type(
        cls,
        value_type: FactValueType,
        info: ValidationInfo,
    ) -> FactValueType:
        """Validate that the declared value type matches the stored value."""

        value = info.data.get("value")

        if value_type == FactValueType.TEXT and not isinstance(value, str):
            raise ValueError("value_type text requires value to be str")

        if value_type == FactValueType.NUMBER and (
            not isinstance(value, (int, float)) or isinstance(value, bool)
        ):
            raise ValueError("value_type number requires value to be int or float")

        if value_type == FactValueType.BOOLEAN and not isinstance(value, bool):
            raise ValueError("value_type boolean requires value to be bool")

        if value_type == FactValueType.LIST and not isinstance(value, list):
            raise ValueError("value_type list requires value to be list")

        if value_type == FactValueType.DICT and not isinstance(value, dict):
            raise ValueError("value_type dict requires value to be dict")

        return value_type
