"""Minimal configuration contract accepted by the LLM factory."""

from abc import ABC, abstractmethod


class BaseLLMBackendConfig(ABC):
    @property
    @abstractmethod
    def provider(self) -> str:
        """Return the backend registration key."""
