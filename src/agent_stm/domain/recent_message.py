"""Domain model for a recent message."""

from typing import Self

from pydantic import Field, model_validator

from .base import DomainModel
from .enums import MessageRole, MessageType
from .limits import MAX_LONG_TEXT_LENGTH
from .types import Identifier, UtcDatetime


class RecentMessage(DomainModel):
    """A recent message retained as bounded short-term reasoning context."""

    message_id: Identifier
    role: MessageRole
    content: str = Field(min_length=1, max_length=MAX_LONG_TEXT_LENGTH)
    message_type: MessageType = MessageType.TEXT
    parent_message_id: Identifier | None = None
    tool_call_id: Identifier | None = None
    created_at: UtcDatetime

    @model_validator(mode="after")
    def validate_message_shape(self) -> Self:
        if self.parent_message_id == self.message_id:
            raise ValueError("message must not reference itself as parent")
        if self.message_type == MessageType.TOOL_CALL and (
            self.role != MessageRole.ASSISTANT or self.tool_call_id is None
        ):
            raise ValueError(
                "tool_call message requires assistant role and tool_call_id"
            )
        if self.message_type == MessageType.TOOL_RESULT and (
            self.role != MessageRole.TOOL or self.tool_call_id is None
        ):
            raise ValueError("tool_result message requires tool role and tool_call_id")
        if self.message_type == MessageType.TEXT and self.role == MessageRole.TOOL:
            raise ValueError("tool role requires tool_result message_type")
        return self
