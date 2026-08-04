"""Automatically enrich and extract structured STM data from agent interactions."""

import logging
from datetime import UTC, datetime
from typing import Protocol
from uuid import uuid4

from agent_stm.domain.enums import QuestionStatus
from agent_stm.domain.open_question import OpenQuestion
from agent_stm.domain.short_term_memory import ShortTermMemory

logger = logging.getLogger(__name__)


class STMEnricher(Protocol):
    """Protocol for STM enrichment strategies."""

    async def enrich_user_goal(
        self,
        memory: ShortTermMemory,
        user_input: str,
    ) -> str | None:
        """Extract or infer user goal from initial user message."""
        ...

    def infer_open_questions(
        self,
        memory: ShortTermMemory,
        assistant_response: str,
    ) -> list[OpenQuestion]:
        """Infer open questions the agent still has."""
        ...

    def should_update_summary(self, memory: ShortTermMemory) -> bool:
        """Decide if conversation summary should be regenerated."""
        ...


class SimpleSTMEnricher:
    """Simple heuristic-based STM enrichment without LLM calls."""

    @staticmethod
    async def enrich_user_goal(
        memory: ShortTermMemory,
        user_input: str,
    ) -> str | None:
        """Extract user goal from first message if not already set."""
        if memory.user_goal:
            return None

        if len(user_input) > 1000:
            return None

        goal = user_input.strip()
        if not goal:
            return None

        logger.debug(
            f"STM enricher: Inferred user goal from first message: {goal[:80]}"
        )
        return goal

    @staticmethod
    def infer_open_questions(
        memory: ShortTermMemory,
        assistant_response: str,
    ) -> list[OpenQuestion]:
        """Detect questions the assistant is asking or still has."""
        questions: list[OpenQuestion] = []

        for existing_q in memory.open_questions:
            if str(existing_q.status) == "open":
                questions.append(existing_q)

        question_phrases = [
            "Do you",
            "Would you",
            "Can you",
            "Could you",
            "What ",
            "When ",
            "Where ",
            "Why ",
            "How ",
            "Which ",
        ]

        sentence_count = 0
        for sentence in assistant_response.split("?"):
            if not sentence.strip():
                continue

            for phrase in question_phrases:
                if phrase in sentence and "?" in (sentence + "?"):
                    sentence_count += 1
                    if sentence_count <= 3:
                        question_text = sentence.strip()
                        if len(question_text) > 10:
                            questions.append(
                                OpenQuestion(
                                    question_id=uuid4().hex,
                                    question=question_text[:1000],
                                    status=QuestionStatus.OPEN,
                                    asked_at=datetime.now(UTC),
                                )
                            )
                    break

        if questions:
            logger.debug(f"STM enricher: Detected {len(questions)} open questions")

        return questions

    @staticmethod
    def should_update_summary(memory: ShortTermMemory) -> bool:
        """Decide if conversation summary should be regenerated."""
        if not memory.conversation_summary:
            return len(memory.recent_messages) >= 6

        recent_count = len(memory.recent_messages)
        return recent_count >= 12 and (recent_count % 6 == 0)
