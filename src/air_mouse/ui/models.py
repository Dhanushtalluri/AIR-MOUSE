"""Immutable view data exchanged between services and the desktop interface."""

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True, slots=True)
class LogEntry:
    """One application log record suitable for display in the UI."""

    timestamp: str
    level: str
    message: str
    source: str = "Application"


@dataclass(frozen=True, slots=True)
class ProfileSummary:
    """A named collection of application preferences."""

    name: str
    description: str = ""


@dataclass(frozen=True, slots=True)
class GesturePreference:
    """User-visible enablement and trigger settings for a gesture."""

    enabled: bool = True
    confidence_threshold: float = 0.75
    cooldown_seconds: float = 0.1
    priority: int = 50


@dataclass(frozen=True, slots=True)
class AppSnapshot:
    """Read-only state consumed by pages and view components."""

    session_status: str = "Ready"
    session_active: bool = False
    camera_status: str = "Not connected"
    camera_device: str = "Auto detect"
    camera_resolution: str = "720p"
    camera_fps: float | None = None
    detected_hands: int = 0
    inference_ms: float | None = None
    current_gesture: str | None = None
    gesture_confidence: float | None = None
    tracking_confidence: float | None = None
    cpu_percent: float | None = None
    memory_mb: float | None = None
    active_profile: str = "Default"
    profiles: tuple[ProfileSummary, ...] = ()
    settings: dict[str, Any] = field(default_factory=dict)
    gestures: dict[str, GesturePreference] = field(default_factory=dict)
    logs: tuple[LogEntry, ...] = ()
    theme: str = "dark"
