"""Configuration source contracts."""

from typing import Protocol

from .models import ApplicationSettings


class SettingsProvider(Protocol):
    """Load validated settings from an external configuration source."""

    def load(self) -> ApplicationSettings:
        """Return one immutable settings snapshot."""
