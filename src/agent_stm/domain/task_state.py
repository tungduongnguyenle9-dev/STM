"""Domain model for current-task lifecycle state."""

from typing import Self

from pydantic import Field, model_validator

from .base import DomainModel
from .enums import TaskStatus
from .types import Identifier, StepText


class TaskState(DomainModel):
    """Lifecycle and step state associated with the current task."""

    task_id: Identifier | None = None
    status: TaskStatus = TaskStatus.IDLE
    status_reason: str | None = Field(
        default=None,
        min_length=1,
        max_length=1000,
    )

    completed_steps: list[StepText] = Field(default_factory=list, max_length=20)
    pending_steps: list[StepText] = Field(default_factory=list, max_length=20)
    current_step: StepText | None = None

    @model_validator(mode="after")
    def validate_task_state(self) -> Self:
        """Validate consistency between task status and step state."""

        if len(self.completed_steps) != len(set(self.completed_steps)):
            raise ValueError("completed_steps must contain unique steps")
        if len(self.pending_steps) != len(set(self.pending_steps)):
            raise ValueError("pending_steps must contain unique steps")
        if set(self.completed_steps) & set(self.pending_steps):
            raise ValueError("completed_steps and pending_steps must not overlap")

        if (
            self.current_step is not None
            and self.current_step not in self.pending_steps
        ):
            raise ValueError("current_step must be included in pending_steps")

        if self.status == TaskStatus.IDLE and self.current_step is not None:
            raise ValueError("idle task must not have current_step")

        if self.status == TaskStatus.COMPLETED and self.pending_steps:
            raise ValueError("completed task must not have pending_steps")
        if self.status == TaskStatus.CANCELLED and self.pending_steps:
            raise ValueError("cancelled task must not have pending_steps")
        if (
            self.status in {TaskStatus.COMPLETED, TaskStatus.CANCELLED}
            and self.current_step is not None
        ):
            raise ValueError("completed or cancelled task must not have current_step")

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

        if self.task_id is None and self.status != TaskStatus.IDLE:
            raise ValueError("task_id is required for a non-idle task")
        if self.task_id is not None and self.status == TaskStatus.IDLE:
            raise ValueError("idle task must not include task_id")
        if self.task_id is None and (self.completed_steps or self.pending_steps):
            raise ValueError("idle task must not include task steps")

        return self
