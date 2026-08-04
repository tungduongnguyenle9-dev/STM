"""Provider port consumed by the language-model application facade."""

from typing import Protocol

from agent_llm.domain.types import LLMRequest, LLMResponse, LLMToolOutput


class LLMProvider(Protocol):
    """Generate and continue model responses without exposing an SDK."""

    @property
    def name(self) -> str:
        """Return the stable provider name."""

    async def generate(self, request: LLMRequest) -> LLMResponse:
        """Generate the first response in one reasoning turn."""

    async def continue_with_tool_outputs(
        self,
        previous_response: LLMResponse,
        tool_outputs: tuple[LLMToolOutput, ...],
    ) -> LLMResponse:
        """Continue a response after application-managed tool execution."""
