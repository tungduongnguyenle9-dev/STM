"""Domain model for an open question."""

from typing import Self

from pydantic import Field, model_validator

from .base import DomainModel
from .enums import QuestionStatus
from .types import Identifier, Priority, UtcDatetime


class OpenQuestion(DomainModel):
    """A question whose answer may affect later session processing."""

    question_id: Identifier
    question: str = Field(min_length=1, max_length=1000)

    status: QuestionStatus = QuestionStatus.OPEN

    answer: str | None = Field(default=None, min_length=1, max_length=2000)

    asked_at: UtcDatetime
    answered_at: UtcDatetime | None = None

    asked_in_message_id: Identifier | None = None
    answered_by_message_id: Identifier | None = None

    related_task_id: Identifier | None = None
    related_step: str | None = Field(default=None, min_length=1, max_length=200)

    priority: Priority = "medium"

    expires_at: UtcDatetime | None = None

    @model_validator(mode="after")
    def validate_question_state(self) -> Self:
        """Validate consistency between question status and answer metadata."""

        answered_statuses = {
            QuestionStatus.ANSWERED,
            QuestionStatus.PARTIALLY_ANSWERED,
        }
        unanswered_statuses = {
            QuestionStatus.OPEN,
            QuestionStatus.CANCELLED,
            QuestionStatus.EXPIRED,
        }

        if self.status in answered_statuses and not self.answer:
            raise ValueError(
                "answered or partially answered question must include answer"
            )

        if self.status == QuestionStatus.OPEN and self.answer is not None:
            raise ValueError("open question must not include answer")
        if (
            self.status in {QuestionStatus.CANCELLED, QuestionStatus.EXPIRED}
            and self.answer is not None
        ):
            raise ValueError("cancelled or expired question must not include answer")

        if self.status in answered_statuses and self.answered_at is None:
            raise ValueError(
                "answered or partially answered question must include answered_at"
            )

        if self.status in unanswered_statuses and self.answered_at is not None:
            raise ValueError("unanswered question must not include answered_at")

        if self.answered_at is not None and self.answered_at < self.asked_at:
            raise ValueError("answered_at must not be before asked_at")

        if self.expires_at is not None and self.expires_at < self.asked_at:
            raise ValueError("expires_at must not be before asked_at")

        return self
