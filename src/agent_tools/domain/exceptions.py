"""Stable errors for tool registration and execution."""


class ToolError(Exception):
    """Base tool runtime error."""


class ToolRegistrationError(ToolError):
    """Raised for duplicate or invalid tool registration."""


class ToolNotFoundError(ToolError):
    """Raised when a requested tool is not registered."""


class ToolApprovalRequiredError(ToolError):
    """Raised when execution requires approval not present in the context."""
