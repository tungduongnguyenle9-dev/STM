"""Unit tests for provider-neutral LLM boundaries."""

import unittest
from dataclasses import dataclass

from agent_llm.application.llm_service import LLMService
from agent_llm.bootstrap import LLMBackendRuntime, LLMFactory
from agent_llm.configuration import BaseLLMBackendConfig
from agent_llm.domain.exceptions import LLMProtocolError
from agent_llm.domain.types import LLMMessage, LLMRequest, LLMResponse
from agent_llm.infrastructure.openai.environment import (
    EnvironmentOpenAILLMBackendConfigLoader,
)
from agent_stm.application.health import HealthCheckResult


@dataclass(frozen=True)
class TestConfig(BaseLLMBackendConfig):
    @property
    def provider(self) -> str:
        return "test"


class TestHealthCheck:
    async def check(self) -> HealthCheckResult:
        return HealthCheckResult("test", True, 0.0)


class RecordingProvider:
    name = "test"

    async def generate(self, request: LLMRequest) -> LLMResponse:
        return LLMResponse(
            response_id="response-1",
            provider=self.name,
            model="test-model",
            output_text=request.messages[-1].content,
            tool_calls=(),
            finish_reason="completed",
        )

    async def continue_with_tool_outputs(self, previous_response, tool_outputs):
        del previous_response, tool_outputs
        raise AssertionError("not expected")


class LLMComponentTests(unittest.IsolatedAsyncioTestCase):
    async def test_service_returns_provider_neutral_response(self) -> None:
        service = LLMService(RecordingProvider())
        response = await service.generate(
            LLMRequest(
                messages=(LLMMessage(role="user", content="hello"),),
                instructions="Answer directly",
            )
        )
        self.assertEqual(response.output_text, "hello")
        self.assertEqual(response.provider, "test")

    async def test_service_rejects_inconsistent_provider(self) -> None:
        class InvalidProvider(RecordingProvider):
            async def generate(self, request: LLMRequest) -> LLMResponse:
                del request
                return LLMResponse(
                    response_id="response-1",
                    provider="other",
                    model="test-model",
                    output_text="hello",
                    tool_calls=(),
                    finish_reason="completed",
                )

        with self.assertRaises(LLMProtocolError):
            await LLMService(InvalidProvider()).generate(
                LLMRequest(
                    messages=(LLMMessage(role="user", content="hello"),),
                    instructions="Answer directly",
                )
            )

    async def test_factory_assembles_registered_provider(self) -> None:
        async def creator(config: BaseLLMBackendConfig) -> LLMBackendRuntime:
            self.assertIsInstance(config, TestConfig)
            return LLMBackendRuntime(RecordingProvider(), TestHealthCheck())

        factory = LLMFactory()
        factory.register(
            provider="test",
            config_class=TestConfig,
            creator_func=creator,
        )
        async with await factory.create(TestConfig()) as container:
            response = await container.llm_service.generate(
                LLMRequest(
                    messages=(LLMMessage(role="user", content="hello"),),
                    instructions="Answer directly",
                )
            )
        self.assertEqual(response.model, "test-model")

    def test_openai_environment_loader_is_typed_and_secret_safe(self) -> None:
        config = EnvironmentOpenAILLMBackendConfigLoader(
            {
                "OPENAI_API_KEY": "secret-test-key",
                "OPENAI_MODEL": "gpt-test",
                "OPENAI_REASONING_EFFORT": "low",
                "OPENAI_STORE_RESPONSES": "false",
            }
        ).load()
        self.assertEqual(config.provider, "openai")
        self.assertEqual(config.model, "gpt-test")
        self.assertEqual(config.reasoning_effort, "low")
        self.assertNotIn("secret-test-key", repr(config))

    def test_openai_environment_requires_api_key(self) -> None:
        with self.assertRaisesRegex(ValueError, "OPENAI_API_KEY"):
            EnvironmentOpenAILLMBackendConfigLoader({}).load()
