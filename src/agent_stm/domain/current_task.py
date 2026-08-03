"""Domain model for the current task."""

from typing import Self

from pydantic import Field, model_validator

from .base import DomainModel
from .types import Identifier, UtcDatetime


class CurrentTask(DomainModel):
    """The task currently associated with a short-term memory session."""

    task_id: Identifier
    title: str = Field(min_length=1, max_length=1000)
    description: str | None = Field(default=None, min_length=1, max_length=2000)
    created_at: UtcDatetime
    updated_at: UtcDatetime

    @model_validator(mode="after")
    def validate_timestamps(self) -> Self:
        if self.updated_at < self.created_at:
            raise ValueError("updated_at must not be before created_at")
        return self
