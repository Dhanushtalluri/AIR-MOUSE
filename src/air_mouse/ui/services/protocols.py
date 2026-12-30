"""Business-service interface used by the desktop presentation layer."""

from typing import Any, Protocol

from air_mouse.ui.models import AppSnapshot, GesturePreference


class DesktopService(Protocol):
    """Operations the UI can request from application business services."""

    def snapshot(self) -> AppSnapshot:
        """Return a read-only snapshot of current application state."""
        ...

    def start_session(self) -> None:
        """Request startup of camera and gesture processing services."""
        ...

    def stop_session(self) -> None:
        """Request shutdown of active camera and gesture processing services."""
        ...

    def request_camera(self, enabled: bool) -> None:
        """Request camera capture startup or shutdown from the runtime."""
        ...

    def export_logs(self, path: str) -> None:
        """Export visible application logs to a user-selected file."""
        ...

    def configure_camera(self, device: str, resolution: str) -> None:
        """Store camera selection and resolution preferences."""
        ...

    def update_settings(self, settings: dict[str, Any]) -> None:
        """Persist or apply user-facing application settings."""
        ...

    def set_theme(self, theme: str) -> None:
        """Persist the selected color theme."""
        ...

    def select_profile(self, name: str) -> None:
        """Activate a named application profile."""
        ...

    def create_profile(self, name: str) -> None:
        """Create a profile using current settings as its starting point."""
        ...

    def delete_profile(self, name: str) -> None:
        """Delete a profile by name."""
        ...

    def update_gestures(self, values: dict[str, GesturePreference]) -> None:
        """Apply gesture enablement and trigger policies."""
        ...

    def clear_logs(self) -> None:
        """Clear in-app log history."""
        ...
