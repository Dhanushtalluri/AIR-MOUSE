"""Local presentation service for preferences and runtime status.

This service keeps editable UI state in memory. A production runtime adapter can be
provided later without changing any page or widget; this default implementation does
not claim that a camera, model, or operating-system controller is connected.
"""

from __future__ import annotations

from collections import deque
from datetime import datetime
import json
from pathlib import Path
from typing import Any

from air_mouse.config import SettingsManager
from air_mouse.monitoring import ProcessMetricsProvider
from air_mouse.ui.models import (
    AppSnapshot,
    GesturePreference,
    LogEntry,
    ProfileSummary,
)


class LocalDesktopService:
    """Hold local UI preferences and expose an injectable runtime boundary."""

    def __init__(
        self,
        initial_settings: dict[str, Any] | None = None,
        settings_manager: SettingsManager | None = None,
    ) -> None:
        """Load persisted YAML preferences or accept injectable settings state."""
        self._settings_manager = settings_manager or SettingsManager()
        self._settings = (
            self._settings_manager.load()
            if initial_settings is None
            else initial_settings
        )
        if initial_settings is not None:
            self._settings = self._settings_manager.save(initial_settings)
        self._theme = str(self._settings.get("ui", {}).get("theme", "dark"))
        self._session_status = "Runtime adapter not connected"
        self._session_active = False
        self._camera_status = "Not connected"
        self._camera_device = "Auto detect"
        self._camera_resolution = str(
            self._settings.get("camera", {}).get("resolution", "720p")
        )
        self._camera_fps: float | None = None
        self._detected_hands = 0
        self._tracking_confidence: float | None = None
        self._current_gesture: str | None = None
        self._inference_ms: float | None = None
        self._profile_config = self._settings.get("profiles", {})
        self._active_profile = str(self._profile_config.get("active", "Default"))
        self._profiles = self._profile_summaries()
        self._gesture_preferences = self._read_gesture_preferences()
        self._metrics_provider = ProcessMetricsProvider()
        self._logs: deque[LogEntry] = deque(maxlen=500)
        self._append_log("INFO", "Desktop interface initialized", "UI")

    def snapshot(self) -> AppSnapshot:
        """Return an immutable presentation snapshot of current local state."""
        metrics = self._metrics_provider.sample()
        return AppSnapshot(
            session_status=self._session_status,
            session_active=self._session_active,
            camera_status=self._camera_status,
            camera_device=self._camera_device,
            camera_resolution=self._camera_resolution,
            camera_fps=self._camera_fps,
            detected_hands=self._detected_hands,
            tracking_confidence=self._tracking_confidence,
            current_gesture=self._current_gesture,
            inference_ms=self._inference_ms,
            cpu_percent=metrics.cpu_percent,
            memory_mb=metrics.memory_mb,
            active_profile=self._active_profile,
            profiles=tuple(self._profiles),
            settings=self._copy_settings(self._settings),
            gestures=dict(self._gesture_preferences),
            logs=tuple(reversed(self._logs)),
            theme=self._theme,
        )

    def start_session(self) -> None:
        """Record a start request until a runtime adapter is configured."""
        self._session_status = "Runtime adapter not connected"
        self._append_log(
            "WARNING",
            "Session start requested, but no runtime adapter is configured",
            "Runtime",
        )

    def stop_session(self) -> None:
        """Return the local session state to idle."""
        self._session_active = False
        self._session_status = "Runtime adapter not connected"
        self._append_log("INFO", "Session stop requested", "Runtime")

    def request_camera(self, enabled: bool) -> None:
        """Retained as the service boundary; the controller owns capture runtime."""
        self._camera_status = "Connecting" if enabled else "Not connected"
        self._session_status = "Starting gesture runtime" if enabled else "Ready"
        self._session_active = False

    def update_camera_runtime(self, status: str, fps: float | None = None) -> None:
        """Update the visible camera state from the asynchronous capture worker."""
        if status != self._camera_status:
            self._camera_status = status
            self._session_active = status == "Connected"
            self._session_status = (
                "Gesture runtime active"
                if status == "Connected"
                else "Camera image unavailable"
                if status == "Image unavailable"
                else "Starting gesture runtime"
                if status == "Connecting"
                else "Ready"
            )
            level = "INFO" if status == "Connected" else "WARNING"
            self._append_log(level, f"Camera status: {status}", "Camera")
        if fps is not None:
            self._camera_fps = fps

    def update_tracking_metrics(
        self,
        hand_count: int,
        confidence: float | None,
        gesture: str,
        inference_ms: float,
    ) -> None:
        """Publish the latest on-device hand tracking measurements."""
        self._detected_hands = hand_count
        self._tracking_confidence = confidence
        self._current_gesture = gesture
        self._inference_ms = inference_ms

    def report_camera_error(self, message: str) -> None:
        """Store a readable camera failure in the application activity log."""
        self._camera_status = "Not connected"
        self._camera_fps = None
        self._session_active = False
        self._session_status = "Camera or tracking error"
        self._append_log("ERROR", message, "Camera")

    def report_runtime_warning(self, message: str) -> None:
        """Add a non-fatal tracking or mouse-control warning to the activity log."""
        self._append_log("WARNING", message, "Runtime")

    def export_logs(self, path: str) -> None:
        """Write current in-app log records as UTF-8 JSON Lines."""
        destination = Path(path)
        with destination.open("w", encoding="utf-8") as output:
            for entry in reversed(self._logs):
                record = {
                    "timestamp": entry.timestamp,
                    "level": entry.level,
                    "message": entry.message,
                    "source": entry.source,
                }
                output.write(json.dumps(record, ensure_ascii=False) + "\n")

    def configure_camera(self, device: str, resolution: str) -> None:
        """Store camera selection while leaving capture lifecycle to a runtime."""
        self._camera_device = device
        self._camera_resolution = resolution
        camera_settings = self._settings.get("camera", {})
        if device == "Auto detect":
            camera_settings["device_index"] = None
        else:
            try:
                camera_settings["device_index"] = int(device)
            except ValueError:
                camera_settings["device_index"] = None
        camera_settings["resolution"] = resolution
        self._persist_settings({"camera": camera_settings})
        self._append_log(
            "INFO",
            f"Camera preference updated: {device}, {resolution}",
            "Settings",
        )

    def update_settings(self, settings: dict[str, Any]) -> None:
        """Merge changed settings into local application preferences."""
        if "theme" in settings:
            settings = dict(settings)
            settings["ui"] = self._deep_merge(
                settings.get("ui", {}), {"theme": settings.pop("theme")}
            )
        self._persist_settings(settings)
        self._theme = str(self._settings.get("ui", {}).get("theme", self._theme))
        camera = self._settings.get("camera", {})
        self._camera_device = (
            "Auto detect"
            if camera.get("device_index") is None
            else str(camera["device_index"])
        )
        self._camera_resolution = str(camera.get("resolution", "720p"))
        self._append_log("INFO", "Settings saved automatically", "Settings")

    def set_theme(self, theme: str) -> None:
        """Store a supported theme preference."""
        if theme not in {"dark", "light"}:
            raise ValueError("Theme must be 'dark' or 'light'.")
        self._theme = theme
        self._persist_settings({"ui": {"theme": theme}})

    def select_profile(self, name: str) -> None:
        """Activate a known profile by name."""
        if not any(profile.name == name for profile in self._profiles):
            raise ValueError(f"Unknown profile: {name}")
        profile = self._profile_config["items"][name]
        profile_settings = profile.get("settings", {})
        defaults = self._settings_manager.defaults()
        current_profiles = self._settings["profiles"]
        applied = self._deep_merge(defaults, profile_settings)
        applied["profiles"] = current_profiles
        self._persist_settings(applied, capture_profile=False)
        self._active_profile = name
        self._profile_config["active"] = name
        self._persist_settings(
            {"profiles": self._profile_config}, capture_profile=False
        )
        self._append_log("INFO", f"Profile activated: {name}", "Profiles")

    def create_profile(self, name: str) -> None:
        """Create a new profile from current preferences."""
        cleaned = name.strip()
        if not cleaned:
            raise ValueError("Profile name cannot be empty.")
        if any(
            profile.name.casefold() == cleaned.casefold()
            for profile in self._profiles
        ):
            raise ValueError(f"A profile named '{cleaned}' already exists.")
        self._profile_config.setdefault("items", {})[cleaned] = {
            "description": "Custom profile",
            "settings": self._copy_settings(
                {
                    key: value
                    for key, value in self._settings.items()
                    if key != "profiles"
                }
            ),
        }
        self._profiles = self._profile_summaries()
        self._persist_settings(
            {"profiles": self._profile_config}, capture_profile=False
        )
        self._append_log("INFO", f"Profile created: {cleaned}", "Profiles")

    def delete_profile(self, name: str) -> None:
        """Delete a custom profile and protect the built-in default profile."""
        if name == "Default":
            raise ValueError("The Default profile cannot be deleted.")
        if name == self._active_profile:
            raise ValueError("Select another profile before deleting the active one.")
        self._profile_config["items"].pop(name, None)
        self._profiles = self._profile_summaries()
        self._persist_settings(
            {"profiles": self._profile_config}, capture_profile=False
        )
        self._append_log("INFO", f"Profile deleted: {name}", "Profiles")

    def update_gestures(self, values: dict[str, GesturePreference]) -> None:
        """Store gesture policy edits from the Gesture Manager page."""
        self._gesture_preferences = dict(values)
        gestures = self._settings["gesture_engine"]["gestures"]
        for name, preference in values.items():
            current = gestures.setdefault(name, {})
            current.update(
                {
                    "enabled": preference.enabled,
                    "confidence_threshold": preference.confidence_threshold,
                    "cooldown_seconds": preference.cooldown_seconds,
                    "priority": preference.priority,
                }
            )
        self._persist_settings({"gesture_engine": {"gestures": gestures}})
        self._append_log("INFO", "Gesture preferences updated", "Gesture Manager")

    def clear_logs(self) -> None:
        """Clear in-memory log history."""
        self._logs.clear()

    def _persist_settings(
        self,
        changes: dict[str, Any],
        *,
        capture_profile: bool = True,
    ) -> None:
        """Save settings and keep the active profile's preference snapshot current."""
        candidate = self._deep_merge(self._settings, changes)
        if capture_profile:
            profiles = candidate.get("profiles", {})
            active = profiles.get("active")
            profile = profiles.get("items", {}).get(active)
            if isinstance(profile, dict):
                profile["settings"] = self._copy_settings(
                    {
                        key: value
                        for key, value in candidate.items()
                        if key != "profiles"
                    }
                )
        self._settings = self._settings_manager.save(candidate)
        self._profile_config = self._settings.get("profiles", {})
        self._profiles = self._profile_summaries()
        self._theme = str(self._settings.get("ui", {}).get("theme", self._theme))
        camera = self._settings.get("camera", {})
        device_index = camera.get("device_index")
        self._camera_device = (
            "Auto detect" if device_index is None else str(device_index)
        )
        self._camera_resolution = str(camera.get("resolution", "720p"))
        self._gesture_preferences = self._read_gesture_preferences()

    def _profile_summaries(self) -> list[ProfileSummary]:
        """Build display profile models from the persisted YAML profile catalog."""
        items = self._profile_config.get("items", {})
        return [
            ProfileSummary(name, str(profile.get("description", "")))
            for name, profile in items.items()
        ]

    @staticmethod
    def _copy_settings(values: dict[str, Any]) -> dict[str, Any]:
        """Return a recursive dictionary copy for page-local editing."""
        result: dict[str, Any] = {}
        for key, value in values.items():
            if isinstance(value, dict):
                result[key] = LocalDesktopService._copy_settings(value)
            else:
                result[key] = value
        return result

    @staticmethod
    def _deep_merge(
        base: dict[str, Any],
        update: dict[str, Any],
    ) -> dict[str, Any]:
        """Merge nested UI settings without mutating the source dictionaries."""
        result = LocalDesktopService._copy_settings(base)
        for key, value in update.items():
            if isinstance(value, dict) and isinstance(result.get(key), dict):
                result[key] = LocalDesktopService._deep_merge(result[key], value)
            else:
                result[key] = value
        return result

    def _read_gesture_preferences(self) -> dict[str, GesturePreference]:
        """Convert package gesture-engine defaults into view data."""
        raw_gestures = self._settings.get("gesture_engine", {}).get("gestures", {})
        preferences: dict[str, GesturePreference] = {}
        for key, values in raw_gestures.items():
            preferences[key] = GesturePreference(
                enabled=bool(values.get("enabled", True)),
                confidence_threshold=float(values.get("confidence_threshold", 0.75)),
                cooldown_seconds=float(values.get("cooldown_seconds", 0.1)),
                priority=int(values.get("priority", 50)),
            )
        return preferences

    def _append_log(self, level: str, message: str, source: str) -> None:
        """Append a timestamped UI-facing service log entry."""
        timestamp = datetime.now().astimezone().strftime("%H:%M:%S")
        self._logs.append(LogEntry(timestamp, level, message, source))
