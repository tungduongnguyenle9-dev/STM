"""Concrete application composition root."""

from collections.abc import Callable, Sequence

from agent_llm import LLMFactory
from agent_llm.infrastructure.openai import register_openai_backend
from agent_orchestration import AgentRunner
from agent_platform.configuration import PlatformConfig
from agent_stm import STMFactory
from agent_stm.infrastructure.redis import register_redis_backend
from agent_tools import ToolRegistry, ToolRuntime
from agent_tools.application.interfaces.tool_handler import ToolHandler
from agent_tools.infrastructure import (
    CalculatorTool,
    CurrentTimeTool,
    UnitConverterTool,
)

from .container import PlatformContainer


class PlatformFactory:
    def __init__(
        self,
        *,
        llm_backend_registrars: Sequence[Callable[[LLMFactory], None]] | None = None,
        stm_backend_registrars: Sequence[Callable[[STMFactory], None]] | None = None,
        tool_handlers: Sequence[ToolHandler] | None = None,
    ) -> None:
        self._llm_backend_registrars = tuple(
            llm_backend_registrars or (register_openai_backend,)
        )
        self._stm_backend_registrars = tuple(
            stm_backend_registrars or (register_redis_backend,)
        )
        self._tool_handlers = tuple(
            tool_handlers
            or (
                CurrentTimeTool(),
                CalculatorTool(),
                UnitConverterTool(),
            )
        )

    async def create(self, config: PlatformConfig) -> PlatformContainer:
        stm_factory = STMFactory()
        for stm_registrar in self._stm_backend_registrars:
            stm_registrar(stm_factory)
        stm = await stm_factory.create(config.stm)

        try:
            llm_factory = LLMFactory()
            for llm_registrar in self._llm_backend_registrars:
                llm_registrar(llm_factory)
            llm = await llm_factory.create(config.llm)
        except Exception:
            await stm.close()
            raise

        registry = ToolRegistry()
        for handler in self._tool_handlers:
            registry.register(handler)
        registry.seal()
        tool_runtime = ToolRuntime(registry, config.tools)
        runner = AgentRunner(
            llm_service=llm.llm_service,
            tool_runtime=tool_runtime,
            memory_manager=stm.memory_manager,
            settings=config.agent,
        )
        return PlatformContainer(agent_runner=runner, llm=llm, stm=stm)
