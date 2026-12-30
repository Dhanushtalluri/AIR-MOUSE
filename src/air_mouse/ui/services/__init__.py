"""Application service interfaces and local service implementation."""

from air_mouse.ui.services.local_service import LocalDesktopService
from air_mouse.ui.services.protocols import DesktopService

__all__ = ["DesktopService", "LocalDesktopService"]
