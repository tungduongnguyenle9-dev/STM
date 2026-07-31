"""Enumerations shared by short-term memory domain models."""

from enum import Enum


class MessageRole(str, Enum):
    """Role of a message retained in short-term memory."""

    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"
    TOOL = "tool"


class MessageType(str, Enum):
    """Kind of a message retained in short-term memory."""

    TEXT = "text"
    TOOL_CALL = "tool_call"
    TOOL_RESULT = "tool_result"


class TaskStatus(str, Enum):
    """Lifecycle status of the current task."""

    IDLE = "idle"
    IN_PROGRESS = "in_progress"
    WAITING = "waiting"
    BLOCKED = "blocked"
    PAUSED = "paused"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class ToolStatus(str, Enum):
    """Execution status of an individual tool call."""

    SUCCESS = "success"
    FAILED = "failed"
    PENDING = "pending"


class ToolExecutionGroupStatus(str, Enum):
    """Execution status of a related group of tool calls."""

    PENDING = "pending"
    RUNNING = "running"
    PARTIAL_SUCCESS = "partial_success"
    SUCCESS = "success"
    FAILED = "failed"


class FactValueType(str, Enum):
    """Declared value type of a temporary fact."""

    TEXT = "text"
    NUMBER = "number"
    BOOLEAN = "boolean"
    LIST = "list"
    DICT = "dict"


class FactStatus(str, Enum):
    """Lifecycle status of a temporary fact."""

    ACTIVE = "active"
    SUPERSEDED = "superseded"
    EXPIRED = "expired"
    CANCELLED = "cancelled"


class ConstraintStatus(str, Enum):
    """Lifecycle status of a temporary constraint."""

    ACTIVE = "active"
    SUPERSEDED = "superseded"
    EXPIRED = "expired"
    CANCELLED = "cancelled"


class ConstraintScope(str, Enum):
    """Scope within which a constraint applies."""

    SESSION = "session"
    TASK = "task"
    STEP = "step"


class QuestionStatus(str, Enum):
    """Answer state of an open question."""

    OPEN = "open"
    ANSWERED = "answered"
    PARTIALLY_ANSWERED = "partially_answered"
    CANCELLED = "cancelled"
    EXPIRED = "expired"


class SummaryStrategy(str, Enum):
    """Strategy used by an external caller to produce a summary."""

    RUNNING_SUMMARY = "running_summary"
    CHECKPOINT_SUMMARY = "checkpoint_summary"
    TASK_HANDOFF_SUMMARY = "task_handoff_summary"
