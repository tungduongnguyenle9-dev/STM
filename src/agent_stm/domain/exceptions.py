"""Stable exception hierarchy for the short-term memory component."""


class STMError(Exception):
    """Base exception for short-term memory component failures."""


class MemoryNotFoundError(STMError):
    """Raised when the requested session memory does not exist."""

    def __init__(self, session_id: str) -> None:
        self.session_id = session_id
        super().__init__(f"Short-term memory not found for session {session_id!r}")


class MemoryAlreadyExistsError(STMError):
    """Raised when memory initialization targets an existing session."""

    def __init__(self, session_id: str) -> None:
        self.session_id = session_id
        super().__init__(f"Short-term memory already exists for session {session_id!r}")


class MemoryConflictError(STMError):
    """Raised when an aggregate has a stale persistence revision."""

    def __init__(
        self,
        session_id: str,
        expected_revision: int,
        actual_revision: int,
    ) -> None:
        self.session_id = session_id
        self.expected_revision = expected_revision
        self.actual_revision = actual_revision
        super().__init__(
            "Short-term memory revision conflict for session "
            f"{session_id!r}: expected {expected_revision}, "
            f"observed {actual_revision}"
        )


class MemoryPersistenceError(STMError):
    """Raised when persistence or serialization of memory fails."""

    def __init__(
        self,
        operation: str,
        session_id: str | None = None,
    ) -> None:
        self.operation = operation
        self.session_id = session_id

        target = f" for session {session_id!r}" if session_id is not None else ""
        super().__init__(f"Short-term memory {operation} failed{target}")


class MemoryPayloadTooLargeError(STMError):
    """Raised before persistence when an aggregate exceeds its byte budget."""

    def __init__(
        self,
        session_id: str,
        *,
        actual_bytes: int,
        maximum_bytes: int,
    ) -> None:
        self.session_id = session_id
        self.actual_bytes = actual_bytes
        self.maximum_bytes = maximum_bytes
        super().__init__(
            "Short-term memory payload exceeds the configured byte budget "
            f"for session {session_id!r}: {actual_bytes} > {maximum_bytes}"
        )
