"""Application composition root for the complete agent platform."""

from agent_platform.bootstrap import PlatformContainer, PlatformFactory
from agent_platform.configuration import (
    EnvironmentPlatformConfigLoader,
    PlatformConfig,
)

__all__ = [
    "EnvironmentPlatformConfigLoader",
    "PlatformConfig",
    "PlatformContainer",
    "PlatformFactory",
]
