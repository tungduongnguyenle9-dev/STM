"""Owned runtime resources for one composed agent platform."""

from agent_llm.bootstrap import LLMContainer
from agent_orchestration import AgentRunner
from agent_stm.bootstrap import STMContainer


class PlatformContainer:
    def __init__(
        self,
        *,
        agent_runner: AgentRunner,
        llm: LLMContainer,
        stm: STMContainer,
    ) -> None:
        self.agent_runner = agent_runner
        self.llm = llm
        self.stm = stm
        self._closed = False

    async def close(self) -> None:
        if self._closed:
            return
        errors: list[Exception] = []
        for container in (self.llm, self.stm):
            try:
                await container.close()
            except Exception as error:
                errors.append(error)
        if errors:
            raise ExceptionGroup("Failed to close platform resources", errors)
        self._closed = True

    async def __aenter__(self) -> "PlatformContainer":
        if self._closed:
            raise RuntimeError("Platform container is closed")
        return self

    async def __aexit__(
        self,
        exc_type: object,
        exc_value: object,
        traceback: object,
    ) -> None:
        del exc_type, exc_value, traceback
        await self.close()
