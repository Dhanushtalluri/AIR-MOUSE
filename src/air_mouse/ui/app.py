"""Desktop application entry point."""

from __future__ import annotations

import sys
from collections.abc import Sequence

from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication, QMessageBox

from air_mouse.config import SettingsManager
from air_mouse.ui.controller import AppController
from air_mouse.ui.main_window import MainWindow
from air_mouse.ui.services.local_service import LocalDesktopService
from air_mouse.ui.theme import ThemeManager


def create_application(
    argv: Sequence[str] | None = None,
    *,
    camera_access_granted: bool = False,
) -> tuple[QApplication, MainWindow, AppController]:
    """Create the application, shell, service adapter, and UI controller."""
    application = QApplication.instance()
    if application is None:
        application = QApplication(list(argv) if argv is not None else sys.argv)
    application.setApplicationName("AI Gesture Mouse")
    application.setOrganizationName("AI Gesture Mouse")
    application.setFont(QFont("Segoe UI", 10))

    service = LocalDesktopService()
    theme_manager = ThemeManager(application)
    window = MainWindow(theme=service.snapshot().theme)
    controller = AppController(
        service,
        theme_manager,
        window,
        camera_access_granted=camera_access_granted,
    )
    application.aboutToQuit.connect(controller.shutdown)
    window.show()
    if camera_access_granted:
        window.navigate("camera")
    return application, window, controller


def main() -> int:
    """Launch the desktop app and return its event-loop exit code."""
    application = QApplication.instance()
    if application is None:
        application = QApplication(sys.argv)
    # ``input.enabled`` is saved only after the user accepted the in-app consent.
    # Reuse that decision on later launches so an already-authorized app can start
    # camera discovery immediately. Windows privacy settings can still block capture.
    camera_access_granted = bool(
        SettingsManager().load().get("input", {}).get("enabled", False)
    )
    if not camera_access_granted:
        answer = QMessageBox.question(
            None,
            "Camera and gesture control",
            "Allow AI Gesture Mouse to use the camera and control the mouse with hand "
            "gestures? Camera frames are processed on this computer and are not saved.\n\n"
            "Windows may also require Camera access and desktop-app access in Privacy settings.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        camera_access_granted = answer == QMessageBox.StandardButton.Yes
    application, _window, _controller = create_application(
        camera_access_granted=camera_access_granted
    )
    return application.exec()
if __name__ == "__main__":
    sys.exit(main())
