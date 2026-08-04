"""Regression tests for semantic STM reconciliation and compaction."""

import unittest

from agent_orchestration.application.memory_extraction import (
    MemoryProjection,
    MemoryReconciler,
)
from agent_stm.domain.constraint import Constraint
from agent_stm.domain.decision_log import DecisionLogItem
from agent_stm.domain.enums import (
    ConstraintScope,
    ConstraintStatus,
    FactStatus,
    QuestionStatus,
)
from agent_stm.domain.open_question import OpenQuestion
from agent_stm.domain.temporary_fact import TemporaryFact
from tests.helpers import NOW, make_memory, make_message


class MemoryReconciliationTests(unittest.TestCase):
    def test_repairs_legacy_duplicates_provenance_and_stale_values(self) -> None:
        memory = make_memory("legacy-flight", with_task=True)
        user_initial = make_message(
            "user-initial",
            content="Tôi tên Dương và muốn bay ngày 16/08.",
        )
        assistant_question = make_message(
            "assistant-question",
            role="assistant",
            content="Bạn bay ngày nào và cần hành lý không?",
        )
        user_details = make_message(
            "user-details",
            content="Hai người, mỗi người 20 kg hành lý.",
        )
        user_change = make_message(
            "user-change",
            content="Đổi ngày bay sang 18/08/2026.",
        )
        user_summary = make_message(
            "user-summary",
            content="Tóm tắt lại yêu cầu.",
        )
        memory.recent_messages = [
            user_initial,
            assistant_question,
            user_details,
            user_change,
            user_summary,
        ]
        memory.temporary_facts = [
            self._fact("fact-day", "travel_day", 16, "number", "user-initial"),
            self._fact(
                "fact-date",
                "travel_date",
                "18/08/2026",
                "text",
                "user-change",
            ),
            self._fact(
                "fact-adults",
                "adult_passenger_count",
                2,
                "number",
                "user-details",
            ),
            self._fact(
                "fact-passengers",
                "passenger_count",
                2,
                "number",
                "user-details",
            ),
            self._fact(
                "fact-baggage-old",
                "checked_baggage",
                "Chưa quyết định",
                "text",
                "user-details",
            ),
            self._fact(
                "fact-baggage",
                "checked_baggage_per_person",
                "20 kg",
                "text",
                "user-details",
            ),
        ]
        memory.constraints = [
            self._constraint(
                "constraint-old-date",
                "Ngày khởi hành là ngày 16, tháng và năm chưa xác định.",
                "user-initial",
            ),
            self._constraint(
                "constraint-new-date",
                "Ngày khởi hành phải là 18/08/2026; ngày 16/08 không còn áp dụng.",
                "user-change",
            ),
            self._constraint(
                "constraint-budget-1",
                "Tổng giá phải dưới 5 triệu đồng.",
                "user-details",
            ),
            self._constraint(
                "constraint-budget-2",
                "Tổng giá dưới 5 triệu đồng cho cả hai, gồm mọi khoản phí.",
                "user-change",
            ),
        ]
        memory.open_questions = [
            OpenQuestion(
                question_id="question-date",
                question="Ngày bay chính xác là ngày nào?",
                status=QuestionStatus.ANSWERED,
                answer="18/08/2026",
                asked_at=NOW,
                answered_at=NOW,
                asked_in_message_id="assistant-question",
                answered_by_message_id="user-summary",
                related_task_id="task-1",
            )
        ]
        memory.decision_log = [
            self._decision(
                "decision-budget-1",
                "Đặt tổng giá dưới 5 triệu đồng.",
                "user-details",
            ),
            self._decision(
                "decision-budget-2",
                "Đặt tổng giá dưới 5 triệu cho cả hai.",
                "user-summary",
            ),
            self._decision(
                "decision-proposal",
                "Có thể so sánh phương án có và không có hành lý.",
                "user-details",
            ),
        ]
        assistant_latest = make_message(
            "assistant-latest",
            role="assistant",
            content="Đã tóm tắt yêu cầu.",
        )
        projection = MemoryProjection.model_validate(
            {
                "user_goal": "Tìm chuyến bay phù hợp",
                "task": {
                    "title": "Tìm chuyến bay",
                    "description": None,
                    "status": "in_progress",
                    "status_reason": None,
                    "completed_steps": ["Thu thập yêu cầu"],
                    "pending_steps": ["Tìm chuyến bay"],
                    "current_step": "Tìm chuyến bay",
                    "starts_new_task": False,
                },
                "facts": [
                    {
                        "key": "travel_date",
                        "value": "18/08/2026",
                        "scope": "task",
                        "source": "user",
                        "source_message_id": "user-change",
                    },
                    {
                        "key": "passenger_count",
                        "value": 2,
                        "scope": "task",
                        "source": "user",
                        "source_message_id": "user-details",
                    },
                    {
                        "key": "checked_baggage_per_person",
                        "value": "20 kg",
                        "scope": "task",
                        "source": "user",
                        "source_message_id": "user-details",
                    },
                ],
                "questions": [
                    {
                        "question_id": "question-date",
                        "question": "Ngày bay chính xác là ngày nào?",
                        "status": "answered",
                        "answer": "18/08/2026",
                        "priority": "high",
                        "asked_in_message_id": "assistant-question",
                        "answered_by_message_id": "user-change",
                    }
                ],
                "constraints": [
                    {
                        "key": "travel_date",
                        "text": "Ngày khởi hành là 18/08/2026.",
                        "scope": "task",
                        "priority": "critical",
                        "source_message_id": "user-change",
                    },
                    {
                        "key": "maximum_total_price",
                        "text": "Tổng giá dưới 5 triệu đồng cho cả hai.",
                        "scope": "task",
                        "priority": "high",
                        "source_message_id": "user-details",
                    },
                ],
                "decisions": [
                    {
                        "key": "maximum_total_price",
                        "decision": "Giới hạn tổng giá dưới 5 triệu đồng.",
                        "reason": "Người dùng đã xác nhận ngân sách.",
                        "source_message_id": "user-details",
                    },
                    {
                        "key": "travel_date_change",
                        "decision": "Đổi ngày bay sang 18/08/2026.",
                        "reason": "Người dùng thay đổi ngày khởi hành.",
                        "source_message_id": "user-change",
                    },
                ],
                "conversation_summary": "Yêu cầu chuyến bay đã được xác nhận.",
            }
        )

        updates = MemoryReconciler().reconcile(
            memory,
            assistant_latest,
            projection,
        )

        active_facts = [
            fact
            for fact in updates.temporary_facts
            if fact.status == FactStatus.ACTIVE
        ]
        self.assertEqual(
            {fact.key for fact in active_facts},
            {"travel_date", "passenger_count", "checked_baggage_per_person"},
        )
        self.assertEqual(
            next(fact.value for fact in active_facts if fact.key == "travel_date"),
            "2026-08-18",
        )
        self.assertEqual(
            len([fact for fact in active_facts if fact.key == "passenger_count"]),
            1,
        )
        active_constraints = [
            item
            for item in updates.constraints
            if item.status == ConstraintStatus.ACTIVE
        ]
        self.assertEqual(len(active_constraints), 2)
        self.assertFalse(
            any("chưa xác định" in item.text for item in active_constraints)
        )
        self.assertEqual(
            updates.open_questions[0].answered_by_message_id,
            "user-change",
        )
        self.assertEqual(len(updates.decisions), 2)
        self.assertFalse(
            any(
                "có thể so sánh" in item.decision.casefold()
                for item in updates.decisions
            )
        )
        self.assertEqual(
            {item.source_message_id for item in updates.decisions},
            {"user-details", "user-change"},
        )
        self.assertLessEqual(len(updates.temporary_facts), 20)
        self.assertLessEqual(len(updates.constraints), 20)
        self.assertLessEqual(len(updates.open_questions), 10)
        self.assertLessEqual(len(updates.decisions), 10)

    @staticmethod
    def _fact(
        fact_id: str,
        key: str,
        value: object,
        value_type: str,
        source_message_id: str,
    ) -> TemporaryFact:
        return TemporaryFact.model_validate(
            {
                "fact_id": fact_id,
                "key": key,
                "value": value,
                "value_type": value_type,
                "source": "user",
                "source_message_id": source_message_id,
                "related_task_id": "task-1",
                "created_at": NOW,
            }
        )

    @staticmethod
    def _constraint(
        constraint_id: str,
        text: str,
        source_message_id: str,
    ) -> Constraint:
        return Constraint(
            constraint_id=constraint_id,
            text=text,
            source="user",
            source_message_id=source_message_id,
            related_task_id="task-1",
            scope=ConstraintScope.TASK,
            created_at=NOW,
        )

    @staticmethod
    def _decision(
        decision_id: str,
        text: str,
        source_message_id: str,
    ) -> DecisionLogItem:
        return DecisionLogItem(
            decision_id=decision_id,
            decision=text,
            source_message_id=source_message_id,
            related_task_id="task-1",
            created_at=NOW,
        )
