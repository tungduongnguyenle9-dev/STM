"""Domain model for a typed temporary fact."""

from math import isfinite
from typing import Literal, Self

from pydantic import Field, ValidationInfo, field_validator, model_validator

from .base import DomainModel
from .enums import FactStatus, FactValueType
from .types import Identifier, MemoryValue, UtcDatetime


class TemporaryFact(DomainModel):
    """A typed fact relevant to the current session or task."""

    fact_id: Identifier

    key: str = Field(min_length=1, max_length=200)
    value: MemoryValue
    value_type: FactValueType

    status: FactStatus = FactStatus.ACTIVE

    source: Literal["user", "tool", "open_question", "agent_inferred"]

    source_message_id: Identifier | None = None
    source_tool_call_id: Identifier | None = None
    source_question_id: Identifier | None = None

    related_task_id: Identifier | None = None

    created_at: UtcDatetime
    updated_at: UtcDatetime | None = None
    expires_at: UtcDatetime | None = None

    supersedes_fact_id: Identifier | None = None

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
        if (
            value_type == FactValueType.NUMBER
            and isinstance(value, float)
            and not isfinite(value)
        ):
            raise ValueError("value_type number requires a finite value")

        if value_type == FactValueType.BOOLEAN and not isinstance(value, bool):
            raise ValueError("value_type boolean requires value to be bool")

        if value_type == FactValueType.LIST and not isinstance(value, list):
            raise ValueError("value_type list requires value to be list")

        if value_type == FactValueType.DICT and not isinstance(value, dict):
            raise ValueError("value_type dict requires value to be dict")

        return value_type

    @model_validator(mode="after")
    def validate_timestamps(self) -> Self:
        for field_name, value in (
            ("updated_at", self.updated_at),
            ("expires_at", self.expires_at),
        ):
            if value is not None and value < self.created_at:
                raise ValueError(f"{field_name} must not be before created_at")
        return self
