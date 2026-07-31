"""Domain model for an open question."""

from datetime import datetime
from typing import Self

from pydantic import BaseModel, Field, model_validator

from .enums import QuestionStatus
from .types import Priority


class OpenQuestion(BaseModel):
    """A question whose answer may affect later session processing."""

    question_id: str
    question: str = Field(max_length=1000)

    status: QuestionStatus = QuestionStatus.OPEN

    answer: str | None = Field(default=None, max_length=2000)

    asked_at: datetime
    answered_at: datetime | None = None

    asked_in_message_id: str | None = None
    answered_by_message_id: str | None = None

    related_task_id: str | None = None
    related_step: str | None = None

    priority: Priority = "medium"

    expires_at: datetime | None = None

    @model_validator(mode="after")
    def validate_question_state(self) -> Self:
        """Validate consistency between question status and answer metadata."""

        if self.status == QuestionStatus.ANSWERED and not self.answer:
            raise ValueError("answered question must include answer")

        if self.status == QuestionStatus.OPEN and self.answer:
            raise ValueError("open question must not include answer")

        if (
            self.status
            in {
                QuestionStatus.ANSWERED,
                QuestionStatus.PARTIALLY_ANSWERED,
            }
            and self.answered_at is None
        ):
            raise ValueError(
                "answered or partially answered question must include answered_at"
            )

        return self
