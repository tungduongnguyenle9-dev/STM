"""Domain model for a recent message."""

from datetime import datetime

from pydantic import BaseModel, Field

from .enums import MessageRole, MessageType


class RecentMessage(BaseModel):
    """A recent message retained as bounded short-term reasoning context."""

    message_id: str
    role: MessageRole
    content: str = Field(max_length=4000)
    message_type: MessageType = MessageType.TEXT
    parent_message_id: str | None = None
    tool_call_id: str | None = None
    created_at: datetime
