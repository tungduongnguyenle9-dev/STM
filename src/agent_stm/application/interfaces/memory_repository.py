"""Persistence abstraction for short-term memory aggregates."""

from abc import ABC, abstractmethod

from agent_stm.domain.short_term_memory import ShortTermMemory


class MemoryRepository(ABC):
    """Asynchronous persistence operations required by the STM application."""

    @abstractmethod
    async def create(self, memory: ShortTermMemory) -> ShortTermMemory:
        """Atomically persist a new aggregate with revision zero.

        Args:
            memory: Validated aggregate with revision zero for a session that
                does not yet exist.

        Returns:
            The persisted aggregate with ``revision`` set to zero.

        Raises:
            MemoryAlreadyExistsError: If the session already exists.
            MemoryConflictError: If ``memory.revision`` is not zero.
            MemoryPersistenceError: If the persistence operation fails.
        """

        raise NotImplementedError

    @abstractmethod
    async def load(self, session_id: str) -> ShortTermMemory:
        """Load an aggregate and its current revision.

        Args:
            session_id: Identifier of the session to load.

        Returns:
            The persisted aggregate with its current ``revision``.

        Raises:
            MemoryNotFoundError: If the session does not exist.
            MemoryPersistenceError: If the persistence operation fails.
        """

        raise NotImplementedError

    @abstractmethod
    async def save(
        self,
        memory: ShortTermMemory,
        *,
        expected_revision: int,
    ) -> ShortTermMemory:
        """Atomically persist an aggregate using optimistic locking.

        The operation succeeds only when the stored revision equals
        ``expected_revision`` and ``memory.revision`` equals
        ``expected_revision``. A successful save increments the revision by
        exactly one and returns the persisted aggregate.

        Args:
            memory: Validated aggregate containing the state to persist.
            expected_revision: Revision observed when the aggregate was loaded.

        Returns:
            The persisted aggregate with its incremented ``revision``.

        Raises:
            MemoryNotFoundError: If the session does not exist.
            MemoryConflictError: If the stored or aggregate revision differs
                from ``expected_revision``.
            MemoryPersistenceError: If the persistence operation fails.
        """

        raise NotImplementedError

    @abstractmethod
    async def delete(
        self,
        session_id: str,
        *,
        expected_revision: int,
    ) -> None:
        """Atomically delete an aggregate using optimistic locking.

        Args:
            session_id: Identifier of the session to delete.
            expected_revision: Revision observed when the aggregate was loaded.

        Raises:
            MemoryNotFoundError: If the session does not exist.
            MemoryConflictError: If the stored revision differs from
                ``expected_revision``.
            MemoryPersistenceError: If the persistence operation fails.
        """

        raise NotImplementedError
