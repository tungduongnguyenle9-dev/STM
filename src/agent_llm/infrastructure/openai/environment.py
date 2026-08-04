"""Environment loader for OpenAI provider settings."""

import os
from collections.abc import Mapping
from typing import cast

from agent_llm.domain.types import ReasoningEffort

from .settings import OpenAILLMBackendConfig


class EnvironmentOpenAILLMBackendConfigLoader:
    def __init__(self, environment: Mapping[str, str] | None = None) -> None:
        self._environment = environment

    def load(self) -> OpenAILLMBackendConfig:
        env = os.environ if self._environment is None else self._environment
        effort = env.get("OPENAI_REASONING_EFFORT", "medium").strip().lower()
        allowed = {"none", "low", "medium", "high", "xhigh", "max"}
        if effort not in allowed:
            raise ValueError(
                "OPENAI_REASONING_EFFORT must be none, low, medium, high, xhigh, or max"
            )
        return OpenAILLMBackendConfig(
            api_key=_required(env, "OPENAI_API_KEY"),
            model=env.get("OPENAI_MODEL", "gpt-5.5").strip() or "gpt-5.5",
            timeout_seconds=_float(env, "OPENAI_TIMEOUT_SECONDS", 60.0),
            max_retries=_int(env, "OPENAI_MAX_RETRIES", 2),
            max_output_tokens=_int(env, "OPENAI_MAX_OUTPUT_TOKENS", 4096),
            reasoning_effort=cast(ReasoningEffort, effort),
            store_responses=_bool(env, "OPENAI_STORE_RESPONSES", False),
        )


def _required(environment: Mapping[str, str], name: str) -> str:
    value = environment.get(name, "").strip()
    if not value:
        raise ValueError(f"Missing required environment variable {name}")
    return value


def _int(environment: Mapping[str, str], name: str, default: int) -> int:
    try:
        return int(environment.get(name, str(default)))
    except ValueError as error:
        raise ValueError(f"{name} must be an integer") from error


def _float(environment: Mapping[str, str], name: str, default: float) -> float:
    try:
        return float(environment.get(name, str(default)))
    except ValueError as error:
        raise ValueError(f"{name} must be a number") from error


def _bool(environment: Mapping[str, str], name: str, default: bool) -> bool:
    raw = environment.get(name)
    if raw is None:
        return default
    normalized = raw.strip().lower()
    if normalized in {"1", "true", "yes", "on"}:
        return True
    if normalized in {"0", "false", "no", "off"}:
        return False
    raise ValueError(f"{name} must be true or false")
