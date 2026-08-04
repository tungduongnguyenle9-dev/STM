"""Provider-neutral application facade for language-model calls."""

from agent_llm.application.interfaces.llm_provider import LLMProvider
from agent_llm.domain.exceptions import LLMProtocolError
from agent_llm.domain.types import LLMRequest, LLMResponse, LLMToolOutput


class LLMService:
    """Expose one stable LLM API to agent orchestration."""

    def __init__(self, provider: LLMProvider) -> None:
        self._provider = provider

    async def generate(self, request: LLMRequest) -> LLMResponse:
        response = await self._provider.generate(request)
        self._validate_response(response)
        return response

    async def continue_with_tool_outputs(
        self,
        previous_response: LLMResponse,
        tool_outputs: tuple[LLMToolOutput, ...],
    ) -> LLMResponse:
        if not tool_outputs:
            raise ValueError("tool_outputs must be non-empty")
        if previous_response.provider != self._provider.name:
            raise LLMProtocolError("Response belongs to a different LLM provider")
        response = await self._provider.continue_with_tool_outputs(
            previous_response,
            tool_outputs,
        )
        self._validate_response(response)
        return response

    def _validate_response(self, response: LLMResponse) -> None:
        if response.provider != self._provider.name:
            raise LLMProtocolError("Provider returned an inconsistent name")
        if response.finish_reason == "tool_calls" and not response.tool_calls:
            raise LLMProtocolError("tool_calls response must contain tool calls")
        if response.finish_reason == "completed" and not response.output_text:
            raise LLMProtocolError("completed response must contain output text")
