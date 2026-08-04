"""Validated settings owned by the OpenAI adapter."""

from dataclasses import dataclass, field

from agent_llm.configuration import BaseLLMBackendConfig
from agent_llm.domain.types import ReasoningEffort


@dataclass(frozen=True, slots=True)
class OpenAILLMBackendConfig(BaseLLMBackendConfig):
    api_key: str = field(repr=False)
    model: str = "gpt-5.5"
    timeout_seconds: float = 60.0
    max_retries: int = 2
    max_output_tokens: int = 4096
    reasoning_effort: ReasoningEffort = "medium"
    store_responses: bool = False

    @property
    def provider(self) -> str:
        return "openai"

    def __post_init__(self) -> None:
        if not self.api_key.strip():
            raise ValueError("OpenAI API key must be non-empty")
        if not self.model.strip():
            raise ValueError("OpenAI model must be non-empty")
        if not 0.1 <= self.timeout_seconds <= 600:
            raise ValueError("OpenAI timeout must be between 0.1 and 600 seconds")
        if not 0 <= self.max_retries <= 10:
            raise ValueError("OpenAI max_retries must be between 0 and 10")
        if not 1 <= self.max_output_tokens <= 128_000:
            raise ValueError("OpenAI max_output_tokens must be between 1 and 128000")
