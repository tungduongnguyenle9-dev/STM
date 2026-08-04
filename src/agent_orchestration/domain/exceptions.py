"""Stable errors raised by agent turn orchestration."""


class AgentRunError(Exception):
    """Raised when one agent turn cannot produce a final response."""


class AgentStoppingLimitError(AgentRunError):
    """Raised when the reasoning loop exceeds configured safety bounds."""
