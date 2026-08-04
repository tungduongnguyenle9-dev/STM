"""HTTP contract tests using an injected chat application boundary."""

import unittest
from datetime import UTC, datetime
from pathlib import Path

from httpx import ASGITransport, AsyncClient

from agent_stm.domain.exceptions import MemoryNotFoundError
from agent_web import create_web_app
from agent_web.application import (
    ChatReply,
    ConversationMessage,
    HealthSnapshot,
    SessionSnapshot,
    ToolActivity,
)


class FakeChatOperations:
    def __init__(self) -> None:
        self.sent_messages: list[tuple[str, str]] = []
        self.reset_sessions: list[str] = []

    async def send_message(self, session_id: str, message: str) -> ChatReply:
        self.sent_messages.append((session_id, message))
        return ChatReply(
            session_id=session_id,
            response="It is noon.",
            model="fake-model",
            memory_revision=2,
            input_tokens=10,
            output_tokens=5,
            total_tokens=15,
            tools=(
                ToolActivity(
                    name="get_current_time",
                    summary="Current time was returned",
                    is_error=False,
                ),
            ),
        )

    async def get_session(self, session_id: str) -> SessionSnapshot:
        if session_id == "missing":
            raise MemoryNotFoundError(session_id)
        return SessionSnapshot(
            session_id=session_id,
            revision=2,
            messages=(
                ConversationMessage(
                    role="user",
                    content="What time is it?",
                    created_at=datetime(2026, 1, 1, tzinfo=UTC),
                ),
                ConversationMessage(
                    role="assistant",
                    content="It is noon.",
                    created_at=datetime(2026, 1, 1, 0, 0, 1, tzinfo=UTC),
                ),
            ),
        )

    async def reset_session(self, session_id: str) -> None:
        self.reset_sessions.append(session_id)

    async def health(self) -> HealthSnapshot:
        return HealthSnapshot(
            ready=True,
            component="stm",
            latency_ms=1.25,
        )


class WebAPITests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.service = FakeChatOperations()
        app = create_web_app(service=self.service)
        self.client = AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://testserver",
        )

    async def asyncTearDown(self) -> None:
        await self.client.aclose()

    async def test_packages_local_chat_interface_and_assets(self) -> None:
        static_root = Path(__file__).resolve().parents[3] / "src/agent_web/static"

        self.assertIn(
            "Conversation workspace",
            (static_root / "index.html").read_text(encoding="utf-8"),
        )
        self.assertIn(
            ".app-shell",
            (static_root / "styles.css").read_text(encoding="utf-8"),
        )
        self.assertIn(
            'fetch(path',
            (static_root / "app.js").read_text(encoding="utf-8"),
        )

    async def test_chat_maps_application_result_to_public_response(self) -> None:
        response = await self.client.post(
            "/api/chat",
            json={"session_id": "web-123", "message": "What time is it?"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            self.service.sent_messages,
            [("web-123", "What time is it?")],
        )
        payload = response.json()
        self.assertEqual(payload["response"], "It is noon.")
        self.assertEqual(payload["usage"]["total_tokens"], 15)
        self.assertEqual(payload["tools"][0]["name"], "get_current_time")

    async def test_chat_rejects_invalid_input_before_application_service(self) -> None:
        response = await self.client.post(
            "/api/chat",
            json={"session_id": "bad session", "message": ""},
        )

        self.assertEqual(response.status_code, 422)
        self.assertEqual(self.service.sent_messages, [])

    async def test_loads_bounded_session_history(self) -> None:
        response = await self.client.get("/api/sessions/web-123")

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["revision"], 2)
        self.assertEqual([item["role"] for item in payload["messages"]], [
            "user",
            "assistant",
        ])

    async def test_missing_session_is_a_credential_safe_not_found(self) -> None:
        response = await self.client.get("/api/sessions/missing")

        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json(), {"detail": "Conversation not found."})

    async def test_reset_and_health_endpoints(self) -> None:
        reset = await self.client.delete("/api/sessions/web-123")
        health = await self.client.get("/api/health")

        self.assertEqual(reset.status_code, 204)
        self.assertEqual(self.service.reset_sessions, ["web-123"])
        self.assertEqual(health.status_code, 200)
        self.assertEqual(
            health.json(),
            {
                "ready": True,
                "component": "stm",
                "latency_ms": 1.25,
                "detail": None,
            },
        )
