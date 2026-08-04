"""End-to-end asynchronous agent reasoning and tool-execution loop."""

import logging
from contextlib import suppress
from datetime import UTC, datetime
from uuid import uuid4

from agent_llm.application.llm_service import LLMService
from agent_llm.domain.exceptions import LLMError
from agent_llm.domain.types import LLMToolOutput, TokenUsage
from agent_orchestration.domain.exceptions import (
    AgentRunError,
    AgentStoppingLimitError,
)
from agent_orchestration.domain.types import RunTurnCommand, TurnResult
from agent_stm.application.memory_manager import (
    MemoryManager,
    StructuredMemoryCollections,
)
from agent_stm.domain.enums import MessageRole
from agent_stm.domain.exceptions import (
    MemoryAlreadyExistsError,
    MemoryNotFoundError,
)
from agent_stm.domain.open_question import OpenQuestion
from agent_stm.domain.recent_message import RecentMessage
from agent_stm.domain.short_term_memory import ShortTermMemory
from agent_stm.domain.tool_execution_group import ToolExecutionGroup
from agent_stm.domain.tool_state import ToolState
from agent_tools.application.tool_runtime import ToolRuntime
from agent_tools.domain.types import (
    ToolExecutionContext,
    ToolInvocation,
    ToolResult,
)

from .context_assembler import ContextAssembler
from .memory_extraction import LLMMemoryExtractor, MemoryExtractor
from .memory_intelligence import ConstraintDetector, MemoryCleanupPolicy
from .memory_projector import MemoryProjector
from .settings import AgentSettings
from .stm_enricher import SimpleSTMEnricher

logger = logging.getLogger(__name__)


class AgentRunner:
    def __init__(
        self,
        *,
        llm_service: LLMService,
        tool_runtime: ToolRuntime,
        memory_manager: MemoryManager,
        settings: AgentSettings | None = None,
        context_assembler: ContextAssembler | None = None,
        memory_projector: MemoryProjector | None = None,
        memory_extractor: MemoryExtractor | None = None,
    ) -> None:
        self._llm = llm_service
        self._tools = tool_runtime
        self._memory = memory_manager
        self._settings = settings or AgentSettings()
        self._context = context_assembler or ContextAssembler(self._settings)
        self._projector = memory_projector or MemoryProjector()
        self._memory_extractor = memory_extractor or LLMMemoryExtractor(llm_service)
        self._stm_enricher = SimpleSTMEnricher()

    async def run_turn(self, command: RunTurnCommand) -> TurnResult:
        correlation_id = uuid4().hex
        user_message_id = uuid4().hex
        user_message = RecentMessage(
            message_id=user_message_id,
            role=MessageRole.USER,
            content=command.user_input,
            created_at=datetime.now(UTC),
        )
        memory = await self._persist_user_message(command.session_id, user_message)

        # Enrich STM with inferred user goal (don't save yet)
        inferred_goal = await self._stm_enricher.enrich_user_goal(
            memory, command.user_input
        )
        if inferred_goal and not memory.user_goal:
            logger.info(
                f"[{correlation_id}] STM enriched: user_goal='{inferred_goal[:80]}'",
                extra={
                    "session_id": command.session_id,
                    "correlation_id": correlation_id,
                },
            )
        else:
            inferred_goal = None

        # Auto-detect constraints from user message (fail-safe approach)
        detected_constraints = ConstraintDetector.detect_from_user_message(
            memory, command.user_input
        )
        if detected_constraints:
            logger.info(
                f"[{correlation_id}] Detected {len(detected_constraints)} "
                "constraint(s)",
                extra={
                    "session_id": command.session_id,
                    "constraints_detected": len(detected_constraints),
                },
            )

        logger.info(
            f"[{correlation_id}] Starting reasoning turn",
            extra={
                "session_id": command.session_id,
                "memory_revision": memory.revision,
                "recent_messages": len(memory.recent_messages),
                "constraints_count": (
                    len(memory.constraints) + len(detected_constraints)
                ),
            },
        )

        request = self._context.build(
            memory,
            self._tools.registry.definitions(),
            correlation_id=correlation_id,
        )
        response = await self._llm.generate(request)

        all_results: list[ToolResult] = []
        tool_states: list[ToolState] = []
        tool_groups: list[ToolExecutionGroup] = []
        total_usage = response.usage

        reasoning_rounds = 0
        while response.finish_reason == "tool_calls":
            if reasoning_rounds >= self._settings.max_reasoning_rounds:
                raise AgentStoppingLimitError(
                    "Agent exceeded the reasoning round limit"
                )
            reasoning_rounds += 1
            if len(response.tool_calls) > self._settings.max_tool_calls_per_round:
                raise AgentStoppingLimitError(
                    "Model exceeded the per-round tool call limit"
                )
            group_id = uuid4().hex
            invocations = tuple(
                ToolInvocation(
                    call_id=call.call_id,
                    tool_name=call.name,
                    arguments=call.arguments,
                )
                for call in response.tool_calls
            )

            logger.info(
                f"[{correlation_id}] Round {reasoning_rounds}: "
                f"Executing {len(invocations)} tool(s)",
                extra={
                    "session_id": command.session_id,
                    "reasoning_round": reasoning_rounds,
                    "tool_count": len(invocations),
                    "tool_names": [inv.tool_name for inv in invocations],
                    "input_tokens": response.usage.input_tokens,
                    "output_tokens": response.usage.output_tokens,
                },
            )

            results = await self._tools.execute_group(
                invocations,
                ToolExecutionContext(
                    session_id=command.session_id,
                    correlation_id=correlation_id,
                ),
            )
            all_results.extend(results)
            tool_states.extend(
                self._projector.tool_states(
                    results,
                    execution_group_id=group_id,
                )
            )
            tool_groups.append(
                self._projector.tool_group(
                    results,
                    execution_group_id=group_id,
                )
            )

            error_count = sum(1 for r in results if r.is_error)
            logger.debug(
                f"[{correlation_id}] Round {reasoning_rounds}: Tool execution complete",
                extra={
                    "session_id": command.session_id,
                    "success_count": len(results) - error_count,
                    "error_count": error_count,
                },
            )

            response = await self._llm.continue_with_tool_outputs(
                response,
                tuple(
                    LLMToolOutput(
                        call_id=result.call_id,
                        output=result.to_model_output(),
                    )
                    for result in results
                ),
            )
            total_usage = self._add_usage(total_usage, response.usage)

        if response.finish_reason != "completed" or not response.output_text:
            raise AgentRunError(
                f"Model did not produce a final response: {response.finish_reason}"
            )

        assistant_message = self._projector.assistant_message(
            message_id=uuid4().hex,
            parent_message_id=user_message_id,
            content=response.output_text,
        )

        logger.info(
            f"[{correlation_id}] Completed reasoning ({reasoning_rounds} round(s))",
            extra={
                "session_id": command.session_id,
                "reasoning_rounds": reasoning_rounds,
                "total_tool_calls": len(all_results),
            },
        )

        extracted = None
        try:
            extracted = await self._memory_extractor.extract(
                memory,
                assistant_message,
                correlation_id=correlation_id,
            )
            total_usage = self._add_usage(total_usage, extracted.usage)
            logger.debug(
                f"[{correlation_id}] STM extraction completed",
                extra={
                    "session_id": command.session_id,
                    "extraction_tokens": extracted.usage.total_tokens,
                },
            )
        except (LLMError, ValueError):
            logger.exception(
                f"[{correlation_id}] Structured memory extraction failed; "
                "preserving the chat turn",
                extra={"session_id": command.session_id},
            )

        # Enrich open questions from assistant response
        # Only infer if there's no LLM extraction (extracted is None)
        inferred_questions: list[OpenQuestion] = []
        if extracted is None:
            inferred_questions = self._stm_enricher.infer_open_questions(
                memory, response.output_text
            )

        # Auto-detect constraints from assistant acknowledgments
        assistant_constraints = ConstraintDetector.detect_from_assistant_message(
            memory, response.output_text
        )

        # Merge extracted updates with detected constraints
        updates = extracted.updates if extracted is not None else None
        all_constraints = list(detected_constraints)
        if updates is not None:
            all_constraints.extend(updates.constraints)
        all_constraints.extend(assistant_constraints)

        # Deduplicate open questions (inferred questions may overlap with extracted)
        all_open_questions = []
        seen_ids = set()
        if updates is not None:
            for q in updates.open_questions:
                if q.question_id not in seen_ids:
                    all_open_questions.append(q)
                    seen_ids.add(q.question_id)
        for q in inferred_questions:
            if q.question_id not in seen_ids:
                all_open_questions.append(q)
                seen_ids.add(q.question_id)

        # Cleanup stale memory items
        removed_facts = MemoryCleanupPolicy.cleanup_stale_facts(memory)
        removed_constraints = MemoryCleanupPolicy.expire_old_constraints(memory)
        removed_decisions = MemoryCleanupPolicy.cleanup_decision_log(memory)

        if removed_facts or removed_constraints or removed_decisions:
            logger.debug(
                f"[{correlation_id}] Memory cleanup: "
                f"removed {removed_facts} facts, "
                f"{removed_constraints} constraints, "
                f"{removed_decisions} decisions",
                extra={"session_id": command.session_id},
            )

        persisted = await self._memory.post_reasoning_update(
            command.session_id,
            assistant_message,
            user_goal=(
                updates.user_goal
                if updates is not None and updates.user_goal
                else (inferred_goal or memory.user_goal)
            ),
            current_task=(
                updates.current_task if updates is not None else memory.current_task
            ),
            task_state=(
                updates.task_state if updates is not None else memory.task_state
            ),
            tool_state_updates=tool_states,
            tool_execution_group_updates=tool_groups,
            structured_collections=(
                StructuredMemoryCollections(
                    constraints=tuple(all_constraints),
                    temporary_facts=updates.temporary_facts,
                    open_questions=tuple(all_open_questions),
                    decision_log=updates.decisions,
                )
                if updates is not None
                else StructuredMemoryCollections(
                    constraints=tuple(all_constraints),
                    temporary_facts=(),
                    open_questions=tuple(all_open_questions),
                    decision_log=(),
                )
            ),
            conversation_summary=(
                updates.conversation_summary
                if updates is not None
                else memory.conversation_summary
            ),
        )

        logger.info(
            f"[{correlation_id}] Turn completed successfully",
            extra={
                "session_id": persisted.session_id,
                "memory_revision": persisted.revision,
                "total_tokens": total_usage.total_tokens,
                "input_tokens": total_usage.input_tokens,
                "output_tokens": total_usage.output_tokens,
                "total_tool_calls": len(all_results),
            },
        )

        return TurnResult(
            session_id=persisted.session_id,
            response=response.output_text,
            memory_revision=persisted.revision,
            model=response.model,
            usage=total_usage,
            tool_results=tuple(all_results),
        )

    async def _persist_user_message(
        self,
        session_id: str,
        message: RecentMessage,
    ) -> ShortTermMemory:
        try:
            return await self._memory.pre_reasoning_update(session_id, message)
        except MemoryNotFoundError:
            with suppress(MemoryAlreadyExistsError):
                await self._memory.initialize(session_id)
            return await self._memory.pre_reasoning_update(session_id, message)

    @staticmethod
    def _add_usage(left: TokenUsage, right: TokenUsage) -> TokenUsage:
        return TokenUsage(
            input_tokens=left.input_tokens + right.input_tokens,
            output_tokens=left.output_tokens + right.output_tokens,
            total_tokens=left.total_tokens + right.total_tokens,
        )
