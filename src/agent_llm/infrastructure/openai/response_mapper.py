"""Map OpenAI SDK responses into provider-neutral domain values."""

import json
from typing import Any, cast

from openai.types.responses import Response, ResponseFunctionToolCall

from agent_llm.domain.exceptions import LLMProtocolError
from agent_llm.domain.types import (
    FinishReason,
    LLMResponse,
    LLMToolCall,
    ProviderContinuation,
    TokenUsage,
)


class OpenAIResponseMapper:
    """Prevent OpenAI SDK objects from escaping the infrastructure adapter."""

    def to_domain(
        self,
        response: Response,
        *,
        continuation: ProviderContinuation,
    ) -> LLMResponse:
        tool_calls: list[LLMToolCall] = []
        for item in response.output:
            if not isinstance(item, ResponseFunctionToolCall):
                continue
            try:
                arguments = json.loads(item.arguments)
            except json.JSONDecodeError as error:
                raise LLMProtocolError(
                    "OpenAI returned invalid JSON tool arguments"
                ) from error
            if not isinstance(arguments, dict):
                raise LLMProtocolError("OpenAI tool arguments must decode to an object")
            tool_calls.append(
                LLMToolCall(
                    call_id=item.call_id,
                    name=item.name,
                    arguments=cast(dict[str, Any], arguments),
                )
            )

        if len({call.call_id for call in tool_calls}) != len(tool_calls):
            raise LLMProtocolError("OpenAI returned duplicate tool call identifiers")

        output_text = response.output_text.strip() or None
        finish_reason: FinishReason
        if tool_calls:
            finish_reason = "tool_calls"
        elif response.status == "completed" and output_text:
            finish_reason = "completed"
        elif response.status == "incomplete":
            finish_reason = "incomplete"
        else:
            finish_reason = "failed"

        usage = response.usage
        normalized_usage = TokenUsage()
        if usage is not None:
            normalized_usage = TokenUsage(
                input_tokens=usage.input_tokens,
                output_tokens=usage.output_tokens,
                total_tokens=usage.total_tokens,
            )

        request_id = cast(str | None, getattr(response, "_request_id", None))
        return LLMResponse(
            response_id=response.id,
            provider="openai",
            model=response.model,
            output_text=output_text,
            tool_calls=tuple(tool_calls),
            finish_reason=finish_reason,
            usage=normalized_usage,
            request_id=request_id,
            continuation=continuation,
        )
