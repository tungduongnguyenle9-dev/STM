"""Backend-neutral configuration contract for STM persistence adapters."""

from abc import ABC, abstractmethod


class BaseSTMBackendConfig(ABC):
    """Base type accepted by :class:`STMFactory`.

    Concrete backends own their settings. The provider identifier is deliberately
    a string so adding a backend does not require changing a core enum.
    """

    @property
    @abstractmethod
    def provider(self) -> str:
        """Return the registry key of the backend creator."""
