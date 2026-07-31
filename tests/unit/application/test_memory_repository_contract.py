"""Run the repository contract against the in-memory test adapter."""

import unittest

from tests.contracts.memory_repository_contract import (
    MemoryRepositoryContract,
)
from tests.helpers import InMemoryRepository


class InMemoryRepositoryContractTests(
    MemoryRepositoryContract,
    unittest.IsolatedAsyncioTestCase,
):
    async def asyncSetUp(self) -> None:
        self.repository = InMemoryRepository()
