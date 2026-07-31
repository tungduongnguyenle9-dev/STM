"""Domain model for the current task."""

from datetime import datetime

from pydantic import BaseModel, Field


class CurrentTask(BaseModel):
    """The task currently associated with a short-term memory session."""

    task_id: str
    title: str = Field(max_length=1000)
    description: str | None = Field(default=None, max_length=2000)
    created_at: datetime
    updated_at: datetime
