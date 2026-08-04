"""Typed configuration snapshot for the platform composition root."""

from dataclasses import dataclass

from agent_llm.configuration import BaseLLMBackendConfig
from agent_orchestration.application.settings import AgentSettings
from agent_stm.configuration import BaseSTMBackendConfig
from agent_tools.application.tool_runtime import ToolRuntimeConfig


@dataclass(frozen=True, slots=True)
class PlatformConfig:
    stm: BaseSTMBackendConfig
    llm: BaseLLMBackendConfig
    agent: AgentSettings = AgentSettings()
    tools: ToolRuntimeConfig = ToolRuntimeConfig()
