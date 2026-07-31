"""Backend-neutral contract shared by every MemoryRepository adapter."""

from agent_stm.application.interfaces.memory_repository import MemoryRepository
from agent_stm.domain.exceptions import (
    MemoryAlreadyExistsError,
    MemoryConflictError,
    MemoryNotFoundError,
)
from tests.helpers import make_memory


class MemoryRepositoryContract:
    """Test mixin that all persistence adapters must satisfy."""

    repository: MemoryRepository

    async def test_contract_create_and_load_round_trip(self) -> None:
        memory = make_memory(session_id="contract-round-trip")

        created = await self.repository.create(memory)
        loaded = await self.repository.load(memory.session_id)

        self.assertEqual(created, memory)  # type: ignore[attr-defined]
        self.assertEqual(loaded, memory)  # type: ignore[attr-defined]

    async def test_contract_duplicate_create_is_rejected(self) -> None:
        memory = make_memory(session_id="contract-duplicate")
        await self.repository.create(memory)

        with self.assertRaises(  # type: ignore[attr-defined]
            MemoryAlreadyExistsError
        ):
            await self.repository.create(memory)

    async def test_contract_save_increments_revision_and_rejects_stale(
        self,
    ) -> None:
        memory = make_memory(session_id="contract-save")
        await self.repository.create(memory)

        saved = await self.repository.save(memory, expected_revision=0)

        self.assertEqual(saved.revision, 1)  # type: ignore[attr-defined]
        with self.assertRaises(MemoryConflictError):  # type: ignore[attr-defined]
            await self.repository.save(memory, expected_revision=0)

    async def test_contract_delete_requires_current_revision(self) -> None:
        memory = make_memory(session_id="contract-delete")
        await self.repository.create(memory)
        saved = await self.repository.save(memory, expected_revision=0)

        with self.assertRaises(MemoryConflictError):  # type: ignore[attr-defined]
            await self.repository.delete(
                memory.session_id,
                expected_revision=0,
            )

        await self.repository.delete(
            memory.session_id,
            expected_revision=saved.revision,
        )
        with self.assertRaises(MemoryNotFoundError):  # type: ignore[attr-defined]
            await self.repository.load(memory.session_id)

    async def test_contract_missing_operations_are_rejected(self) -> None:
        with self.assertRaises(MemoryNotFoundError):  # type: ignore[attr-defined]
            await self.repository.load("contract-missing")
        with self.assertRaises(MemoryNotFoundError):  # type: ignore[attr-defined]
            await self.repository.delete(
                "contract-missing",
                expected_revision=0,
            )
