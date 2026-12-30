"""Validated configuration for camera capture."""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Literal

Resolution = Literal["720p", "1080p"]


@dataclass(frozen=True, slots=True)
class CameraConfig:
    """Camera selection and capture options.

    ``camera_index=None`` selects the first available camera. Supported requested
    resolutions are 720p (1280x720) and 1080p (1920x1080).
    """

    camera_index: int | None = None
    resolution: Resolution = "720p"
    frames_per_second: int = 30
    max_devices: int = 10
    reconnect_attempts: int = 3
    reconnect_delay_seconds: float = 0.5
    backend: int | None = None

    def __post_init__(self) -> None:
        """Reject invalid values early, before opening hardware resources."""
        if self.camera_index is not None and self.camera_index < 0:
            raise ValueError("camera_index must be non-negative or None.")
        if self.resolution not in ("720p", "1080p"):
            raise ValueError("resolution must be either '720p' or '1080p'.")
        if self.frames_per_second <= 0:
            raise ValueError("frames_per_second must be greater than zero.")
        if self.max_devices <= 0:
            raise ValueError("max_devices must be greater than zero.")
        if self.reconnect_attempts < 0:
            raise ValueError("reconnect_attempts cannot be negative.")
        if self.reconnect_delay_seconds < 0:
            raise ValueError("reconnect_delay_seconds cannot be negative.")

    @property
    def frame_size(self) -> tuple[int, int]:
        """Return requested capture dimensions as ``(width, height)``."""
        return (1280, 720) if self.resolution == "720p" else (1920, 1080)

    @classmethod
    def from_mapping(cls, values: Mapping[str, Any]) -> "CameraConfig":
        """Build camera options from a mapping such as the ``camera`` YAML section."""
        return cls(
            camera_index=values.get("device_index"),
            resolution=values.get("resolution", "720p"),
            frames_per_second=values.get("frames_per_second", 30),
            max_devices=values.get("max_devices", 10),
            reconnect_attempts=values.get("reconnect_attempts", 3),
            reconnect_delay_seconds=values.get("reconnect_delay_seconds", 0.5),
            backend=values.get("backend"),
        )
