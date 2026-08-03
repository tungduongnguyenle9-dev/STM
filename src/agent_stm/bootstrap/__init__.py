"""STM component composition and resource lifecycle."""

from .backend_runtime import AsyncShutdownHook, STMBackendRuntime
from .container import STMContainer
from .factory import STMBackendCreator, STMFactory

__all__ = [
    "AsyncShutdownHook",
    "STMBackendCreator",
    "STMBackendRuntime",
    "STMContainer",
    "STMFactory",
]
