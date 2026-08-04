"""OpenAI SDK response mapping stays inside the concrete adapter."""

import unittest
from dataclasses import dataclass

from openai.types.responses import (
    Response,
    ResponseFunctionToolCall,
    ResponseOutputMessage,
    ResponseOutputText,
)

from agent_llm.domain.exceptions import LLMProtocolError
from agent_llm.infrastructure.openai.response_mapper import OpenAIResponseMapper


@dataclass(frozen=True)
class Continuation:
    provider: str = "openai"


class OpenAIResponseMapperTests(unittest.TestCase):
    def setUp(self) -> None:
        self.mapper = OpenAIResponseMapper()

    def test_maps_function_call_arguments(self) -> None:
        response = Response.model_construct(
            id="response-1",
            model="gpt-test",
            status="completed",
            output=[
                ResponseFunctionToolCall(
                    arguments='{"timezone":"UTC"}',
                    call_id="call-1",
                    name="get_current_time",
                    type="function_call",
                )
            ],
            usage=None,
            error=None,
        )
        mapped = self.mapper.to_domain(response, continuation=Continuation())
        self.assertEqual(mapped.finish_reason, "tool_calls")
        self.assertEqual(mapped.tool_calls[0].arguments, {"timezone": "UTC"})

    def test_maps_final_text(self) -> None:
        response = Response.model_construct(
            id="response-2",
            model="gpt-test",
            status="completed",
            output=[
                ResponseOutputMessage(
                    id="message-1",
                    content=[
                        ResponseOutputText(
                            annotations=[],
                            text="Final answer",
                            type="output_text",
                        )
                    ],
                    role="assistant",
                    status="completed",
                    type="message",
                )
            ],
            usage=None,
            error=None,
        )
        mapped = self.mapper.to_domain(response, continuation=Continuation())
        self.assertEqual(mapped.finish_reason, "completed")
        self.assertEqual(mapped.output_text, "Final answer")

    def test_rejects_invalid_function_arguments(self) -> None:
        response = Response.model_construct(
            id="response-3",
            model="gpt-test",
            status="completed",
            output=[
                ResponseFunctionToolCall(
                    arguments="not-json",
                    call_id="call-1",
                    name="get_current_time",
                    type="function_call",
                )
            ],
            usage=None,
            error=None,
        )
        with self.assertRaises(LLMProtocolError):
            self.mapper.to_domain(response, continuation=Continuation())
