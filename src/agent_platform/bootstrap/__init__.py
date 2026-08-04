"""Full platform composition and owned resource lifecycle."""

from .container import PlatformContainer
from .factory import PlatformFactory

__all__ = ["PlatformContainer", "PlatformFactory"]
