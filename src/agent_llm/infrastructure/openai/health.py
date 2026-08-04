"""Credential-safe OpenAI readiness probe."""

from time import perf_counter

from openai import AsyncOpenAI

from agent_llm.application.health import HealthCheckResult


class OpenAIHealthCheck:
    def __init__(self, client: AsyncOpenAI, *, model: str) -> None:
        self._client = client
        self._model = model

    async def check(self) -> HealthCheckResult:
        started_at = perf_counter()
        try:
            await self._client.models.retrieve(self._model)
        except Exception as error:
            return HealthCheckResult(
                name="llm",
                healthy=False,
                latency_seconds=perf_counter() - started_at,
                detail=f"OpenAI{type(error).__name__}",
            )
        return HealthCheckResult(
            name="llm",
            healthy=True,
            latency_seconds=perf_counter() - started_at,
        )
