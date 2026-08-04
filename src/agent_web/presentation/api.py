"""Typed local HTTP API for chat, history, reset, and readiness."""

import logging
from datetime import datetime
from typing import Annotated, cast

from fastapi import APIRouter, HTTPException, Request, Response, status
from pydantic import BaseModel, ConfigDict, Field

from agent_stm.domain.exceptions import MemoryNotFoundError
from agent_stm.domain.limits import MAX_IDENTIFIER_LENGTH, MAX_LONG_TEXT_LENGTH
from agent_web.application import ChatOperations

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api")

SessionId = Annotated[
    str,
    Field(
        min_length=1,
        max_length=MAX_IDENTIFIER_LENGTH,
        pattern=r"^[A-Za-z0-9][A-Za-z0-9._:-]*$",
    ),
]


class _StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class ChatRequest(_StrictModel):
    session_id: SessionId
    message: str = Field(min_length=1, max_length=MAX_LONG_TEXT_LENGTH)


class UsageResponse(_StrictModel):
    input_tokens: int = Field(ge=0)
    output_tokens: int = Field(ge=0)
    total_tokens: int = Field(ge=0)


class ToolActivityResponse(_StrictModel):
    name: str
    summary: str
    is_error: bool


class ChatResponse(_StrictModel):
    session_id: str
    response: str
    model: str
    memory_revision: int = Field(ge=0)
    usage: UsageResponse
    tools: list[ToolActivityResponse]


class MessageResponse(_StrictModel):
    role: str
    content: str
    created_at: datetime


class SessionResponse(_StrictModel):
    session_id: str
    revision: int = Field(ge=0)
    messages: list[MessageResponse]


class HealthResponse(_StrictModel):
    ready: bool
    component: str
    latency_ms: float = Field(ge=0)
    detail: str | None = None


def _service(request: Request) -> ChatOperations:
    return cast(ChatOperations, request.app.state.chat_service)


@router.post("/chat", response_model=ChatResponse)
async def chat(payload: ChatRequest, request: Request) -> ChatResponse:
    try:
        reply = await _service(request).send_message(
            payload.session_id,
            payload.message,
        )
    except Exception:
        logger.exception("Agent chat turn failed for session %s", payload.session_id)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=(
                "The agent could not complete this turn. "
                "Check the local server log."
            ),
        ) from None
    return ChatResponse(
        session_id=reply.session_id,
        response=reply.response,
        model=reply.model,
        memory_revision=reply.memory_revision,
        usage=UsageResponse(
            input_tokens=reply.input_tokens,
            output_tokens=reply.output_tokens,
            total_tokens=reply.total_tokens,
        ),
        tools=[
            ToolActivityResponse(
                name=tool.name,
                summary=tool.summary,
                is_error=tool.is_error,
            )
            for tool in reply.tools
        ],
    )


@router.get("/sessions/{session_id}", response_model=SessionResponse)
async def get_session(session_id: SessionId, request: Request) -> SessionResponse:
    try:
        snapshot = await _service(request).get_session(session_id)
    except MemoryNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found.",
        ) from None
    return SessionResponse(
        session_id=snapshot.session_id,
        revision=snapshot.revision,
        messages=[
            MessageResponse(
                role=message.role,
                content=message.content,
                created_at=message.created_at,
            )
            for message in snapshot.messages
        ],
    )


@router.delete(
    "/sessions/{session_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def reset_session(session_id: SessionId, request: Request) -> Response:
    await _service(request).reset_session(session_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/health", response_model=HealthResponse)
async def health(request: Request) -> HealthResponse:
    snapshot = await _service(request).health()
    return HealthResponse(
        ready=snapshot.ready,
        component=snapshot.component,
        latency_ms=snapshot.latency_ms,
        detail=snapshot.detail,
    )
