"""Centralized size limits for the bounded short-term memory aggregate."""

from typing import Final

MAX_IDENTIFIER_LENGTH: Final = 128
MAX_SHORT_TEXT_LENGTH: Final = 1_000
MAX_LONG_TEXT_LENGTH: Final = 4_000
MAX_SUMMARY_LENGTH: Final = 16_000
MAX_MEMORY_VALUE_ITEMS: Final = 50

MAX_RECENT_MESSAGES: Final = 10
MAX_TOOL_STATES: Final = 5
MAX_TOOL_EXECUTION_GROUPS: Final = 5
MAX_CONSTRAINTS: Final = 20
MAX_TEMPORARY_FACTS: Final = 20
MAX_OPEN_QUESTIONS: Final = 10
MAX_DECISION_LOG_ITEMS: Final = 10
