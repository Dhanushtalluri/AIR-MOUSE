"""Camera discovery, configuration, and frame capture interfaces."""

from air_mouse.camera.config import CameraConfig
from air_mouse.camera.discovery import CameraDiscovery
from air_mouse.camera.manager import CameraManager

__all__ = ["CameraConfig", "CameraDiscovery", "CameraManager"]
