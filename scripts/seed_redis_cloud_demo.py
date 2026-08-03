"""Create one realistic STM session for inspection in Redis Insight."""

from __future__ import annotations

import asyncio
import os
import sys
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SOURCE_ROOT = PROJECT_ROOT / "src"
if str(SOURCE_ROOT) not in sys.path:
    sys.path.insert(0, str(SOURCE_ROOT))

from agent_stm import STMFactory  # noqa: E402
from agent_stm.domain.constraint import Constraint  # noqa: E402
from agent_stm.domain.current_task import CurrentTask  # noqa: E402
from agent_stm.domain.decision_log import DecisionLogItem  # noqa: E402
from agent_stm.domain.exceptions import STMError  # noqa: E402
from agent_stm.domain.open_question import OpenQuestion  # noqa: E402
from agent_stm.domain.recent_message import RecentMessage  # noqa: E402
from agent_stm.domain.task_state import TaskState  # noqa: E402
from agent_stm.domain.temporary_fact import TemporaryFact  # noqa: E402
from agent_stm.domain.tool_state import ToolState  # noqa: E402
from agent_stm.infrastructure.redis import (  # noqa: E402
    EnvironmentRedisSTMBackendConfigLoader,
    register_redis_backend,
)


async def seed() -> None:
    if os.getenv("ALLOW_DEMO_SEED", "").strip().lower() not in {
        "1",
        "true",
        "yes",
        "on",
    }:
        raise RuntimeError("Refusing to seed Redis without ALLOW_DEMO_SEED=true")
    now = datetime.now(UTC)
    config = EnvironmentRedisSTMBackendConfigLoader().load()
    if config.environment == "production":
        raise RuntimeError("Demo data must never be seeded into production Redis")
    factory = STMFactory()
    register_redis_backend(factory)
    container = await factory.create(config)
    manager = container.memory_manager
    key_prefix = config.repository.key_prefix
    ttl_seconds = config.repository.ttl_seconds
    session_id = f"redis-insight-demo-{uuid4().hex[:8]}"
    redis_key = f"{key_prefix}{session_id}"

    async with container:
        health = await container.health_check.check()
        if not health.healthy:
            raise RuntimeError(f"STM is not ready ({health.detail})")
        await manager.initialize(session_id)
        task = CurrentTask(
            task_id="task-demo-1",
            title="Inspect short-term memory in Redis Insight",
            description="Create realistic STM data and inspect its JSON value.",
            created_at=now,
            updated_at=now,
        )
        active_state = TaskState(
            task_id=task.task_id,
            status="in_progress",
            pending_steps=["Write STM demo", "Inspect key in Redis Insight"],
            current_step="Write STM demo",
        )

        await manager.pre_reasoning_update(
            session_id,
            RecentMessage(
                message_id="message-user-1",
                role="user",
                content="Create a demo STM record so I can inspect it.",
                created_at=now,
            ),
            user_goal="Understand how STM is stored in Redis Cloud",
            current_task=task,
            task_state=active_state,
            constraint_updates=[
                Constraint(
                    constraint_id="constraint-demo-1",
                    text="Keep the demo record for Redis Insight inspection.",
                    source="user",
                    priority="high",
                    created_at=now,
                )
            ],
            temporary_fact_updates=[
                TemporaryFact(
                    fact_id="fact-demo-1",
                    key="demo_ttl_seconds",
                    value=ttl_seconds,
                    value_type="number",
                    source="agent_inferred",
                    related_task_id=task.task_id,
                    created_at=now,
                )
            ],
            open_question_updates=[
                OpenQuestion(
                    question_id="question-demo-1",
                    question="Can you see this record in Redis Insight?",
                    related_task_id=task.task_id,
                    priority="medium",
                    asked_at=now,
                )
            ],
        )

        final_state = TaskState(
            task_id=task.task_id,
            status="waiting",
            status_reason="Waiting for the user to inspect Redis Insight.",
            completed_steps=["Write STM demo"],
            pending_steps=["Inspect key in Redis Insight"],
            current_step="Inspect key in Redis Insight",
        )
        persisted = await manager.post_reasoning_update(
            session_id,
            RecentMessage(
                message_id="message-assistant-1",
                role="assistant",
                content="The STM demo record is ready in Redis Cloud.",
                parent_message_id="message-user-1",
                created_at=now,
            ),
            task_state=final_state,
            tool_state_updates=[
                ToolState(
                    tool_call_id="tool-demo-1",
                    tool_name="redis_cloud_write",
                    status="success",
                    input_summary="Persist a complete STM JSON aggregate.",
                    output_summary=f"Created Redis key {redis_key}.",
                    called_at=now,
                    completed_at=now,
                    related_task_id=task.task_id,
                    result_consumed=True,
                )
            ],
            decision_log_updates=[
                DecisionLogItem(
                    decision_id="decision-demo-1",
                    decision="Store the demo through MemoryManager.",
                    reason="Exercise the same application path used in production.",
                    related_task_id=task.task_id,
                    created_at=now,
                )
            ],
        )

        print(f"Created key: {redis_key}")
        print(f"Revision: {persisted.revision}")
        print(f"Schema version: {persisted.schema_version}")
        print(f"Configured TTL: {ttl_seconds} seconds")
        print(
            "Contents: "
            f"{len(persisted.recent_messages)} messages, "
            f"{len(persisted.constraints)} constraint, "
            f"{len(persisted.temporary_facts)} fact, "
            f"{len(persisted.open_questions)} open question, "
            f"{len(persisted.tool_state)} tool state"
        )


def main() -> int:
    """Seed demo data with concise, credential-safe failures."""

    try:
        asyncio.run(seed())
    except (STMError, ValueError, RuntimeError) as error:
        print(f"Redis demo seed failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
