"""Composition boundary for the local FastAPI delivery adapter."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from agent_platform import EnvironmentPlatformConfigLoader, PlatformFactory
from agent_web.application import ChatOperations, PlatformChatService
from agent_web.presentation import router

_STATIC_ROOT = Path(__file__).resolve().parent / "static"


def create_web_app(
    *,
    service: ChatOperations | None = None,
    platform_factory: PlatformFactory | None = None,
    config_loader: EnvironmentPlatformConfigLoader | None = None,
) -> FastAPI:
    """Create the local web app with injectable boundaries for tests."""

    factory = platform_factory or PlatformFactory()
    loader = config_loader or EnvironmentPlatformConfigLoader()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        if service is not None:
            app.state.chat_service = service
            yield
            return

        platform = await factory.create(loader.load())
        app.state.chat_service = PlatformChatService(
            agent_runner=platform.agent_runner,
            memory_manager=platform.stm.memory_manager,
            health_check=platform.stm.health_check,
        )
        try:
            yield
        finally:
            await platform.close()

    app = FastAPI(
        title="Agent STM Local",
        version="0.1.0",
        lifespan=lifespan,
    )
    if service is not None:
        app.state.chat_service = service
    app.include_router(router)
    app.mount("/assets", StaticFiles(directory=_STATIC_ROOT), name="assets")

    @app.get("/", include_in_schema=False, response_class=FileResponse)
    async def index() -> FileResponse:
        return FileResponse(_STATIC_ROOT / "index.html")

    return app
