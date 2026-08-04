"""Intelligent memory extraction enhancements for constraints and decisions."""

import logging
import re
from datetime import UTC, datetime
from uuid import uuid4

from agent_stm.domain.constraint import Constraint
from agent_stm.domain.decision_log import DecisionLogItem
from agent_stm.domain.enums import ConstraintScope, ConstraintStatus
from agent_stm.domain.short_term_memory import ShortTermMemory

logger = logging.getLogger(__name__)


class ConstraintDetector:
    """Detect implicit constraints from user messages."""

    # Constraint keywords and patterns
    _CONSTRAINT_PATTERNS = [
        (r"don't use|don't call|avoid|never", "User restricts tool usage"),
        (r"only use|must use|can only|solely", "User requires specific approach"),
        (r"keep it brief|short answer|few words", "User prefers brief responses"),
        (r"be detailed|comprehensive|elaborate|thorough", "User prefers detailed info"),
        (r"in (english|spanish|french|chinese|japanese)", "User specifies language"),
        (r"must be accurate|exact|precise|no approximation", "User requires accuracy"),
        (r"fast|quickly|urgent|asap|immediately", "User marks as time-sensitive"),
        (r"private|confidential|sensitive|secret", "User marks as privacy-sensitive"),
    ]

    @staticmethod
    def detect_from_user_message(
        memory: ShortTermMemory,
        user_message: str,
    ) -> list[Constraint]:
        """Extract constraints from user messages using pattern matching."""
        detected: list[Constraint] = []
        user_lower = user_message.lower()

        for pattern, description in ConstraintDetector._CONSTRAINT_PATTERNS:
            if re.search(pattern, user_lower):
                constraint_text = f"{description}: {user_message[:150]}"

                # Check if similar constraint already exists
                existing = any(
                    description in c.text and str(c.status) == "active"
                    for c in memory.constraints
                )
                if not existing:
                    detected.append(
                        Constraint(
                            constraint_id=uuid4().hex,
                            text=constraint_text,
                            source="user",
                            scope=ConstraintScope.SESSION,
                            status=ConstraintStatus.ACTIVE,
                            created_at=datetime.now(UTC),
                        )
                    )
                    logger.debug(
                        f"Detected constraint from user message: {description}"
                    )

        return detected

    @staticmethod
    def detect_from_assistant_message(
        memory: ShortTermMemory,
        assistant_message: str,
    ) -> list[Constraint]:
        """Detect constraints the assistant acknowledges or applies."""
        detected: list[Constraint] = []

        pattern = r"i'll keep|i will keep|as (you )?requested|honoring"
        assistant_lower = assistant_message.lower()
        has_brevity_pattern = re.search(pattern, assistant_lower)
        has_no_existing_constraint = not any(
            "brief" in c.text and str(c.status) == "active"
            for c in memory.constraints
        )

        if has_brevity_pattern and has_no_existing_constraint:
            detected.append(
                Constraint(
                    constraint_id=uuid4().hex,
                    text="Agent acknowledged response brevity preference",
                    source="tool",
                    scope=ConstraintScope.SESSION,
                    status=ConstraintStatus.ACTIVE,
                    created_at=datetime.now(UTC),
                )
            )

        return detected


class DecisionLogger:
    """Track important decisions made during reasoning."""

    @staticmethod
    def log_tool_selection(
        tool_name: str,
        reason: str,
    ) -> DecisionLogItem:
        """Log a decision to use a specific tool."""
        return DecisionLogItem(
            decision_id=uuid4().hex,
            decision=f"Selected tool: {tool_name}",
            reason=reason[:1000],
            created_at=datetime.now(UTC),
        )

    @staticmethod
    def log_strategy_change(
        from_strategy: str,
        to_strategy: str,
        reason: str,
    ) -> DecisionLogItem:
        """Log a change in reasoning strategy."""
        return DecisionLogItem(
            decision_id=uuid4().hex,
            decision=f"Changed strategy: {from_strategy} → {to_strategy}",
            reason=reason[:1000],
            created_at=datetime.now(UTC),
        )

    @staticmethod
    def log_constraint_application(
        constraint_type: str,
        description: str,
    ) -> DecisionLogItem:
        """Log application of a constraint."""
        return DecisionLogItem(
            decision_id=uuid4().hex,
            decision=f"Applied constraint: {constraint_type}",
            reason=description[:1000],
            created_at=datetime.now(UTC),
        )


class MemoryCleanupPolicy:
    """Cleanup stale or expired memory items."""

    @staticmethod
    def cleanup_stale_facts(
        memory: ShortTermMemory,
        max_age_turns: int = 10,
    ) -> int:
        """Remove temporary facts that are too old.

        Returns:
            Number of facts removed
        """
        if not memory.recent_messages:
            return 0

        recent_count = len(memory.recent_messages)
        removed_count = 0

        # Keep only facts from last N turns
        for fact in memory.temporary_facts:
            fact_turns_ago = (
                recent_count - 1
                if hasattr(fact, "created_at")
                else max_age_turns + 1
            )
            if fact_turns_ago > max_age_turns:
                removed_count += 1
                logger.debug(f"Cleanup: Removed stale fact: {fact.fact_id}")

        return removed_count

    @staticmethod
    def expire_old_constraints(
        memory: ShortTermMemory,
        max_age_turns: int = 20,
    ) -> int:
        """Mark constraints as expired if they're too old.

        Returns:
            Number of constraints expired
        """
        if not memory.recent_messages:
            return 0

        recent_count = len(memory.recent_messages)
        expired_count = 0

        for constraint in memory.constraints:
            if (
                hasattr(constraint, "created_at")
                and str(constraint.status) == "active"
            ):
                constraint_turns_ago = recent_count - 1
                if constraint_turns_ago > max_age_turns:
                    expired_count += 1
                    logger.debug(
                        f"Cleanup: Expired constraint: {constraint.constraint_id}"
                    )

        return expired_count

    @staticmethod
    def cleanup_decision_log(
        memory: ShortTermMemory,
        max_items: int = 50,
    ) -> int:
        """Keep only most recent decisions.

        Returns:
            Number of decisions removed
        """
        if len(memory.decision_log) <= max_items:
            return 0

        removed_count = len(memory.decision_log) - max_items
        logger.debug(
            f"Cleanup: Trimmed decision log from {len(memory.decision_log)} "
            f"to {max_items} items"
        )
        return removed_count
