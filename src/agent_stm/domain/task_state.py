"""Domain model for current-task lifecycle state."""

from typing import Self

from pydantic import BaseModel, Field, model_validator

from .enums import TaskStatus


class TaskState(BaseModel):
    """Lifecycle and step state associated with the current task."""

    task_id: str | None = None
    status: TaskStatus = TaskStatus.IDLE
    status_reason: str | None = Field(default=None, max_length=1000)

    completed_steps: list[str] = Field(default_factory=list, max_length=20)
    pending_steps: list[str] = Field(default_factory=list, max_length=20)
    current_step: str | None = None

    @model_validator(mode="after")
    def validate_task_state(self) -> Self:
        """Validate consistency between task status and step state."""

        if (
            self.current_step is not None
            and self.current_step not in self.pending_steps
        ):
            raise ValueError("current_step must be included in pending_steps")

        if self.status == TaskStatus.IDLE and self.current_step is not None:
            raise ValueError("idle task must not have current_step")

        if self.status == TaskStatus.COMPLETED and self.pending_steps:
            raise ValueError("completed task must not have pending_steps")

        if (
            self.status
            in {
                TaskStatus.WAITING,
                TaskStatus.BLOCKED,
                TaskStatus.PAUSED,
            }
            and not self.status_reason
        ):
            raise ValueError(
                "waiting, blocked, and paused states must include status_reason"
            )

        return self
