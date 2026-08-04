"""OpenAI Responses API implementation of the provider-neutral LLM port."""

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any, cast

import openai
from openai import AsyncOpenAI
from openai.types.responses import (
    Response,
    ResponseInputParam,
    ResponseTextConfigParam,
    ToolParam,
)
from openai.types.shared_params import Reasoning

from agent_llm.domain.exceptions import (
    LLMAuthenticationError,
    LLMProtocolError,
    LLMRateLimitError,
    LLMTimeoutError,
    LLMUnavailableError,
)
from agent_llm.domain.types import LLMRequest, LLMResponse, LLMToolOutput

from .response_mapper import OpenAIResponseMapper
from .settings import OpenAILLMBackendConfig


@dataclass(frozen=True, slots=True)
class _OpenAIContinuation:
    request: LLMRequest
    input_items: tuple[dict[str, Any], ...]

    @property
    def provider(self) -> str:
        return "openai"


class OpenAIResponsesProvider:
    """Call OpenAI while keeping SDK types inside this adapter."""

    def __init__(
        self,
        client: AsyncOpenAI,
        config: OpenAILLMBackendConfig,
        *,
        mapper: OpenAIResponseMapper | None = None,
    ) -> None:
        self._client = client
        self._config = config
        self._mapper = mapper or OpenAIResponseMapper()

    @property
    def name(self) -> str:
        return "openai"

    async def generate(self, request: LLMRequest) -> LLMResponse:
        input_items = tuple(
            {"role": message.role, "content": message.content}
            for message in request.messages
        )
        return await self._create_response(request, input_items)

    async def continue_with_tool_outputs(
        self,
        previous_response: LLMResponse,
        tool_outputs: tuple[LLMToolOutput, ...],
    ) -> LLMResponse:
        state = previous_response.continuation
        if not isinstance(state, _OpenAIContinuation):
            raise LLMProtocolError("Missing or invalid OpenAI continuation state")
        expected_ids = {call.call_id for call in previous_response.tool_calls}
        output_ids = {output.call_id for output in tool_outputs}
        if (
            expected_ids != output_ids
            or len(output_ids) != len(tool_outputs)
            or len(expected_ids) != len(previous_response.tool_calls)
        ):
            raise LLMProtocolError(
                "Tool outputs must match the preceding OpenAI tool calls"
            )
        output_items = tuple(
            {
                "type": "function_call_output",
                "call_id": output.call_id,
                "output": output.output,
            }
            for output in tool_outputs
        )
        return await self._create_response(
            state.request,
            state.input_items + output_items,
        )

    async def _create_response(
        self,
        request: LLMRequest,
        input_items: tuple[dict[str, Any], ...],
    ) -> LLMResponse:
        tools = tuple(self._map_tool(tool) for tool in request.tools)
        metadata = (
            {"correlation_id": request.correlation_id}
            if request.correlation_id is not None
            else None
        )
        try:
            response = await self._client.responses.create(
                model=self._config.model,
                instructions=request.instructions,
                input=cast(ResponseInputParam, list(input_items)),
                tools=cast(Iterable[ToolParam], tools),
                max_output_tokens=min(
                    request.max_output_tokens,
                    self._config.max_output_tokens,
                ),
                reasoning=cast(Reasoning, {"effort": request.reasoning_effort}),
                parallel_tool_calls=request.parallel_tool_calls,
                metadata=metadata,
                store=self._config.store_responses,
                text=cast(
                    ResponseTextConfigParam,
                    self._map_text_config(request),
                ),
            )
        except openai.AuthenticationError as error:
            raise LLMAuthenticationError(
                "OpenAI rejected the configured credentials"
            ) from error
        except openai.RateLimitError as error:
            raise LLMRateLimitError("OpenAI rate limit exceeded") from error
        except openai.APITimeoutError as error:
            raise LLMTimeoutError("OpenAI request timed out") from error
        except openai.APIConnectionError as error:
            raise LLMUnavailableError("OpenAI connection failed") from error
        except openai.APIStatusError as error:
            if error.status_code >= 500:
                raise LLMUnavailableError("OpenAI service failed") from error
            raise LLMProtocolError("OpenAI rejected the model request") from error

        if not isinstance(response, Response):
            raise LLMProtocolError("OpenAI unexpectedly returned a stream")
        serialized_output = tuple(
            item.model_dump(mode="json", exclude_none=True) for item in response.output
        )
        continuation = _OpenAIContinuation(
            request=request,
            input_items=input_items + serialized_output,
        )
        return self._mapper.to_domain(response, continuation=continuation)

    @staticmethod
    def _map_tool(tool: object) -> dict[str, Any]:
        from agent_llm.domain.types import LLMToolDefinition

        if not isinstance(tool, LLMToolDefinition):
            raise TypeError("tools must contain LLMToolDefinition values")
        schema = dict(tool.input_schema)
        if schema.get("type") != "object":
            raise ValueError(f"Tool {tool.name!r} input schema must be an object")
        OpenAIResponsesProvider._validate_strict_schema(
            schema,
            path=tool.name,
        )
        return {
            "type": "function",
            "name": tool.name,
            "description": tool.description,
            "parameters": schema,
            "strict": True,
        }

    @staticmethod
    def _map_text_config(request: LLMRequest) -> dict[str, Any]:
        output = request.structured_output
        if output is None:
            return {"format": {"type": "text"}}
        schema = dict(output.schema)
        OpenAIResponsesProvider._validate_strict_schema(
            schema,
            path=output.name,
        )
        response_format: dict[str, Any] = {
            "type": "json_schema",
            "name": output.name,
            "schema": schema,
            "strict": output.strict,
        }
        if output.description is not None:
            response_format["description"] = output.description
        return {"format": response_format}

    @staticmethod
    def _validate_strict_schema(schema: dict[str, Any], *, path: str) -> None:
        schema_type = schema.get("type")
        types = (
            {schema_type}
            if isinstance(schema_type, str)
            else set(schema_type or [])
        )
        if "object" in types:
            if schema.get("additionalProperties") is not False:
                raise ValueError(
                    f"Tool schema object {path!r} must disable additionalProperties"
                )
            properties = schema.get("properties")
            required = schema.get("required")
            if not isinstance(properties, dict) or set(properties) != set(
                required or []
            ):
                raise ValueError(
                    f"Tool schema object {path!r} must require every property"
                )
            for name, child in properties.items():
                if isinstance(child, dict):
                    OpenAIResponsesProvider._validate_strict_schema(
                        child,
                        path=f"{path}.{name}",
                    )
        items = schema.get("items")
        if "array" in types and isinstance(items, dict):
            OpenAIResponsesProvider._validate_strict_schema(
                items,
                path=f"{path}[]",
            )
        for keyword in ("anyOf", "oneOf"):
            alternatives = schema.get(keyword)
            if isinstance(alternatives, list):
                for index, child in enumerate(alternatives):
                    if isinstance(child, dict):
                        OpenAIResponsesProvider._validate_strict_schema(
                            child,
                            path=f"{path}.{keyword}[{index}]",
                        )
        definitions = schema.get("$defs")
        if isinstance(definitions, dict):
            for name, child in definitions.items():
                if isinstance(child, dict):
                    OpenAIResponsesProvider._validate_strict_schema(
                        child,
                        path=f"{path}.$defs.{name}",
                    )
