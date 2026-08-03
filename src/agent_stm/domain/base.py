"""Shared validation policy for all persisted STM domain models."""

from pydantic import BaseModel, ConfigDict


class DomainModel(BaseModel):
    """Fail-fast base model for data that can be persisted in short-term memory."""

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        validate_assignment=True,
        use_enum_values=True,
    )
