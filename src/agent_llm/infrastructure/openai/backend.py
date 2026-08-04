"""OpenAI provider registration and runtime construction."""

from openai import AsyncOpenAI

from agent_llm.bootstrap import LLMBackendRuntime, LLMFactory
from agent_llm.configuration import BaseLLMBackendConfig

from .health import OpenAIHealthCheck
from .responses_provider import OpenAIResponsesProvider
from .settings import OpenAILLMBackendConfig


def register_openai_backend(factory: LLMFactory) -> None:
    factory.register(
        provider="openai",
        config_class=OpenAILLMBackendConfig,
        creator_func=create_openai_backend,
    )


async def create_openai_backend(
    config: BaseLLMBackendConfig,
) -> LLMBackendRuntime:
    if not isinstance(config, OpenAILLMBackendConfig):
        raise TypeError(
            f"openai requires OpenAILLMBackendConfig, got {type(config).__name__}"
        )
    client = AsyncOpenAI(
        api_key=config.api_key,
        timeout=config.timeout_seconds,
        max_retries=config.max_retries,
    )
    return LLMBackendRuntime(
        provider=OpenAIResponsesProvider(client, config),
        health_check=OpenAIHealthCheck(client, model=config.model),
        shutdown_hooks=(client.close,),
    )
