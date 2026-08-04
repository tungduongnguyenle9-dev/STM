"""Inbound contract implemented by the local chat application service."""

from typing import Protocol

from .models import ChatReply, HealthSnapshot, SessionSnapshot


class ChatOperations(Protocol):
    async def send_message(self, session_id: str, message: str) -> ChatReply:
        """Run one complete model/tool/STM turn."""

        ...

    async def get_session(self, session_id: str) -> SessionSnapshot:
        """Return the bounded conversation currently retained in STM."""

        ...

    async def reset_session(self, session_id: str) -> None:
        """Idempotently remove one local conversation."""

        ...

    async def health(self) -> HealthSnapshot:
        """Return credential-safe local readiness."""

        ...
