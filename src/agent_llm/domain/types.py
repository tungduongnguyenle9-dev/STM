"""Provider-neutral request and response values for language models."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, Literal, Protocol

MessageRole = Literal["developer", "user", "assistant"]
ReasoningEffort = Literal["none", "low", "medium", "high", "xhigh", "max"]
FinishReason = Literal["completed", "tool_calls", "incomplete", "failed"]


class ProviderContinuation(Protocol):
    """Opaque provider-owned state needed to continue one reasoning turn."""

    @property
    def provider(self) -> str:
        """Return the provider that owns this continuation."""

        ...


@dataclass(frozen=True, slots=True)
class LLMMessage:
    """One provider-neutral conversational message."""

    role: MessageRole
    content: str

    def __post_init__(self) -> None:
        if not self.content.strip():
            raise ValueError("LLM message content must be non-empty")


@dataclass(frozen=True, slots=True)
class LLMToolDefinition:
    """A function tool exposed to a language model."""

    name: str
    description: str
    input_schema: Mapping[str, Any]

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("LLM tool name must be non-empty")
        if not self.description.strip():
            raise ValueError("LLM tool description must be non-empty")


@dataclass(frozen=True, slots=True)
class LLMToolCall:
    """Validated tool invocation requested by a model."""

    call_id: str
    name: str
    arguments: Mapping[str, Any]


@dataclass(frozen=True, slots=True)
class LLMToolOutput:
    """Application-produced output for one model tool call."""

    call_id: str
    output: str


@dataclass(frozen=True, slots=True)
class LLMStructuredOutput:
    """Provider-neutral JSON Schema requested for a model response."""

    name: str
    schema: Mapping[str, Any]
    description: str | None = None
    strict: bool = True

    def __post_init__(self) -> None:
        normalized_name = self.name.replace("-", "").replace("_", "")
        if not normalized_name.isalnum() or len(self.name) > 64:
            raise ValueError(
                "Structured output name must contain only letters, digits, "
                "underscores, or hyphens and be at most 64 characters"
            )
        if self.schema.get("type") != "object":
            raise ValueError("Structured output root schema must be an object")


@dataclass(frozen=True, slots=True)
class TokenUsage:
    """Normalized token accounting returned by a provider."""

    input_tokens: int = 0
    output_tokens: int = 0
    total_tokens: int = 0


@dataclass(frozen=True, slots=True)
class LLMRequest:
    """Provider-neutral input for one model response."""

    messages: tuple[LLMMessage, ...]
    instructions: str
    tools: tuple[LLMToolDefinition, ...] = ()
    max_output_tokens: int = 4096
    reasoning_effort: ReasoningEffort = "medium"
    parallel_tool_calls: bool = True
    correlation_id: str | None = None
    structured_output: LLMStructuredOutput | None = None

    def __post_init__(self) -> None:
        if not self.messages:
            raise ValueError("LLM request requires at least one message")
        if not self.instructions.strip():
            raise ValueError("LLM instructions must be non-empty")
        if self.max_output_tokens < 1:
            raise ValueError("max_output_tokens must be positive")


@dataclass(frozen=True, slots=True)
class LLMResponse:
    """Provider-neutral model response with opaque continuation state."""

    response_id: str
    provider: str
    model: str
    output_text: str | None
    tool_calls: tuple[LLMToolCall, ...]
    finish_reason: FinishReason
    usage: TokenUsage = field(default_factory=TokenUsage)
    request_id: str | None = None
    continuation: ProviderContinuation | None = field(default=None, repr=False)
