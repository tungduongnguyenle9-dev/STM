"""Build the complete platform config from one environment snapshot."""

import os
from collections.abc import Mapping

from agent_llm.infrastructure.openai import (
    EnvironmentOpenAILLMBackendConfigLoader,
)
from agent_orchestration.application.settings import AgentSettings
from agent_stm.infrastructure.redis import EnvironmentRedisSTMBackendConfigLoader
from agent_tools.application.tool_runtime import ToolRuntimeConfig

from .models import PlatformConfig


class EnvironmentPlatformConfigLoader:
    def __init__(self, environment: Mapping[str, str] | None = None) -> None:
        self._environment = environment

    def load(self) -> PlatformConfig:
        environment = os.environ if self._environment is None else self._environment
        openai_config = EnvironmentOpenAILLMBackendConfigLoader(environment).load()
        return PlatformConfig(
            stm=EnvironmentRedisSTMBackendConfigLoader(environment).load(),
            llm=openai_config,
            agent=AgentSettings(
                max_reasoning_rounds=_positive_int(
                    environment,
                    "AGENT_MAX_REASONING_ROUNDS",
                    8,
                ),
                max_output_tokens=openai_config.max_output_tokens,
                reasoning_effort=openai_config.reasoning_effort,
            ),
            tools=ToolRuntimeConfig(
                max_parallel_calls=_positive_int(
                    environment,
                    "TOOL_MAX_PARALLEL_CALLS",
                    4,
                ),
                default_timeout_seconds=_positive_float(
                    environment,
                    "TOOL_DEFAULT_TIMEOUT_SECONDS",
                    30.0,
                ),
            ),
        )


def _positive_int(
    environment: Mapping[str, str],
    name: str,
    default: int,
) -> int:
    try:
        value = int(environment.get(name, str(default)))
    except ValueError as error:
        raise ValueError(f"{name} must be an integer") from error
    if value <= 0:
        raise ValueError(f"{name} must be positive")
    return value


def _positive_float(
    environment: Mapping[str, str],
    name: str,
    default: float,
) -> float:
    try:
        value = float(environment.get(name, str(default)))
    except ValueError as error:
        raise ValueError(f"{name} must be a number") from error
    if value <= 0:
        raise ValueError(f"{name} must be positive")
    return value
