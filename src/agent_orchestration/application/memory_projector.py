"""Project runtime outcomes into bounded STM summaries."""

from datetime import UTC, datetime

from agent_stm.domain.enums import (
    MessageRole,
    ToolExecutionGroupStatus,
    ToolStatus,
)
from agent_stm.domain.limits import MAX_LONG_TEXT_LENGTH
from agent_stm.domain.recent_message import RecentMessage
from agent_stm.domain.tool_execution_group import ToolExecutionGroup
from agent_stm.domain.tool_state import ToolState
from agent_tools.domain.types import ToolResult


class MemoryProjector:
    def assistant_message(
        self,
        *,
        message_id: str,
        parent_message_id: str,
        content: str,
    ) -> RecentMessage:
        bounded_content = content
        if len(bounded_content) > MAX_LONG_TEXT_LENGTH:
            bounded_content = bounded_content[: MAX_LONG_TEXT_LENGTH - 1] + "…"
        return RecentMessage(
            message_id=message_id,
            role=MessageRole.ASSISTANT,
            content=bounded_content,
            parent_message_id=parent_message_id,
            created_at=datetime.now(UTC),
        )

    def tool_states(
        self,
        results: tuple[ToolResult, ...],
        *,
        execution_group_id: str,
    ) -> tuple[ToolState, ...]:
        return tuple(
            ToolState(
                tool_call_id=result.call_id,
                tool_name=result.tool_name,
                status=(ToolStatus.FAILED if result.is_error else ToolStatus.SUCCESS),
                input_summary=f"Model requested {result.tool_name}",
                output_summary=result.summary[:2000],
                error_message=(
                    (result.error_type or "ToolError") if result.is_error else None
                ),
                called_at=result.called_at,
                completed_at=result.completed_at,
                execution_group_id=execution_group_id,
                result_consumed=True,
            )
            for result in results
        )

    def tool_group(
        self,
        results: tuple[ToolResult, ...],
        *,
        execution_group_id: str,
    ) -> ToolExecutionGroup:
        successes = sum(not result.is_error for result in results)
        if successes == len(results):
            status = ToolExecutionGroupStatus.SUCCESS
        elif successes == 0:
            status = ToolExecutionGroupStatus.FAILED
        else:
            status = ToolExecutionGroupStatus.PARTIAL_SUCCESS
        return ToolExecutionGroup(
            execution_group_id=execution_group_id,
            tool_call_ids=[result.call_id for result in results],
            status=status,
            started_at=min(result.called_at for result in results),
            completed_at=max(result.completed_at for result in results),
        )
