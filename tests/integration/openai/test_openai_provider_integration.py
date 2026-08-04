"""Opt-in contract smoke tests against the real OpenAI Responses API."""

import json
import os
import unittest

from agent_llm.domain.types import (
    LLMMessage,
    LLMRequest,
    LLMStructuredOutput,
)
from agent_llm.infrastructure.openai.backend import create_openai_backend
from agent_llm.infrastructure.openai.environment import (
    EnvironmentOpenAILLMBackendConfigLoader,
)


@unittest.skipUnless(
    os.getenv("RUN_OPENAI_INTEGRATION_TESTS", "false").lower() == "true"
    and bool(os.getenv("OPENAI_API_KEY")),
    "Set RUN_OPENAI_INTEGRATION_TESTS=true and OPENAI_API_KEY to call OpenAI",
)
class OpenAIProviderIntegrationTests(unittest.IsolatedAsyncioTestCase):
    async def test_generates_real_response(self) -> None:
        config = EnvironmentOpenAILLMBackendConfigLoader().load()
        runtime = await create_openai_backend(config)
        try:
            response = await runtime.provider.generate(
                LLMRequest(
                    messages=(LLMMessage(role="user", content="Reply with OK"),),
                    instructions="Reply with exactly OK and nothing else.",
                    max_output_tokens=16,
                    reasoning_effort="none",
                )
            )
            self.assertEqual(response.provider, "openai")
            self.assertTrue(
                response.model == config.model
                or response.model.startswith(f"{config.model}-")
            )
            self.assertTrue(response.output_text)
        finally:
            for hook in runtime.shutdown_hooks:
                await hook()

    async def test_generates_real_schema_constrained_response(self) -> None:
        config = EnvironmentOpenAILLMBackendConfigLoader().load()
        runtime = await create_openai_backend(config)
        try:
            response = await runtime.provider.generate(
                LLMRequest(
                    messages=(
                        LLMMessage(
                            role="user",
                            content="My name is Duong and I depart from Hanoi.",
                        ),
                    ),
                    instructions="Extract the user profile.",
                    max_output_tokens=128,
                    reasoning_effort="low",
                    structured_output=LLMStructuredOutput(
                        name="user_profile",
                        schema={
                            "type": "object",
                            "properties": {
                                "name": {"type": "string"},
                                "origin": {"type": "string"},
                            },
                            "required": ["name", "origin"],
                            "additionalProperties": False,
                        },
                    ),
                )
            )
            self.assertEqual(response.finish_reason, "completed")
            payload = json.loads(response.output_text or "")
            self.assertEqual(payload["name"].casefold(), "duong")
            self.assertEqual(payload["origin"].casefold(), "hanoi")
        finally:
            for hook in runtime.shutdown_hooks:
                await hook()
