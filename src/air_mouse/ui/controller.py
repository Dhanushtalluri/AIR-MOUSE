"""Application controller connecting the UI to business-service interfaces."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QObject, QTimer, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QMessageBox

from air_mouse.ui.main_window import MainWindow
from air_mouse.ui.models import AppSnapshot
from air_mouse.ui.services.protocols import DesktopService
from air_mouse.ui.services.camera_runtime import CameraRuntime
from air_mouse.ui.theme import ThemeManager


class AppController(QObject):
    """Coordinate page signals, application services, and periodic refreshes."""

    def __init__(
        self,
        service: DesktopService,
        theme_manager: ThemeManager,
        window: MainWindow,
        *,
        camera_access_granted: bool = False,
    ) -> None:
        """Connect UI actions to service operations and initialize refresh timer."""
        super().__init__(window)
        self._service = service
        self._theme_manager = theme_manager
        self._window = window
        self._camera_access_granted = camera_access_granted
        self._auto_connect_camera = camera_access_granted
        self._camera_runtime = CameraRuntime(self)
        self._camera_runtime.frame_ready.connect(self._window.pages["camera"].set_frame)
        self._camera_runtime.frame_ready.connect(self._window.pages["dashboard"].set_frame)
        self._camera_runtime.status_changed.connect(self._camera_status_changed)
        self._camera_runtime.fps_changed.connect(self._camera_fps_changed)
        self._camera_runtime.tracking_changed.connect(self._tracking_metrics)
        self._camera_runtime.failed.connect(self._camera_failed)
        self._camera_runtime.warning.connect(self._camera_warning)
        self._camera_runtime.devices_found.connect(self._camera_devices_found)
        self._connect_signals()
        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self.refresh)
        self._timer.start()
        self.refresh()

    def _connect_signals(self) -> None:
        """Wire view events without placing business behavior in the pages."""
        pages = self._window.pages
        dashboard = pages["dashboard"]
        dashboard.session_requested.connect(self._set_session)
        camera = pages["camera"]
        camera.camera_requested.connect(self._service.request_camera)
        camera.camera_requested.connect(self._toggle_camera_runtime)
        camera.configuration_changed.connect(self._configure_camera)
        camera.refresh_devices_requested.connect(self._camera_runtime.discover)
        settings = pages["settings"]
        settings.settings_saved.connect(self._save_settings)
        settings.theme_selected.connect(self._set_theme)
        self._window.theme_requested.connect(self._set_theme)
        profiles = pages["profiles"]
        profiles.profile_create_requested.connect(self._create_profile)
        profiles.profile_select_requested.connect(self._select_profile)
        profiles.profile_delete_requested.connect(self._delete_profile)
        gestures = pages["gestures"]
        gestures.preferences_saved.connect(self._update_gestures)
        logs = pages["logs"]
        logs.clear_requested.connect(self._clear_logs)
        logs.export_requested.connect(self._export_logs)
        camera.camera_settings_requested.connect(self._open_camera_settings)
        if self._camera_access_granted:
            self._service.update_settings({"input": {"enabled": True}})
            self._camera_runtime.discover()
        else:
            camera.set_camera_warning(
                "Camera and gesture access is paused. Use Connect camera to grant "
                "access and start tracking."
            )

    def shutdown(self) -> None:
        """Release camera resources as the desktop application exits."""
        self._camera_runtime.shutdown()

    def refresh(self) -> None:
        """Pull a fresh immutable snapshot into all presentation pages."""
        try:
            snapshot = self._service.snapshot()
            self._window.update_snapshot(snapshot)
            if snapshot.theme != self._theme_manager.theme:
                self._theme_manager.set_theme(snapshot.theme)
                self._window.set_theme(snapshot.theme)
        except Exception as exc:  # Keep transient service failures visible and recoverable.
            self._show_error("Refresh failed", exc)

    def _set_session(self, enabled: bool) -> None:
        self._run_service_action(
            self._service.start_session if enabled else self._service.stop_session
        )

    def _configure_camera(self, device: str, resolution: str) -> None:
        def configure() -> None:
            self._service.configure_camera(device, resolution)
            if self._service.snapshot().camera_status in {"Connected", "Connecting"}:
                index = None if device == "Auto detect" else int(device)
                self._camera_runtime.start(
                    index, resolution, self._service.snapshot().settings
                )

        self._run_service_action(configure)

    def _toggle_camera_runtime(self, enabled: bool) -> None:
        """Start or stop real capture using the current page selection."""
        camera = self._window.pages["camera"]
        if enabled:
            if not self._camera_access_granted:
                answer = QMessageBox.question(
                    self._window,
                    "Allow camera and mouse control",
                    "Allow this app to use your camera and move/click the mouse with "
                    "hand gestures? Camera images are processed on this device.",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No,
                )
                if answer != QMessageBox.StandardButton.Yes:
                    self._service.update_camera_runtime("Not connected")
                    self.refresh()
                    return
                self._camera_access_granted = True
                self._auto_connect_camera = True
                self._service.update_settings({"input": {"enabled": True}})
                self._service.request_camera(True)
                self._camera_runtime.discover()
                self.refresh()
                return
            selected = camera.device_combo.currentText()
            device_index = None if selected == "Auto detect" else int(selected)
            self._service.request_camera(True)
            self._camera_runtime.start(
                device_index,
                camera.resolution_combo.currentText(),
                self._service.snapshot().settings,
            )
        else:
            self._camera_runtime.stop()
            self._camera_status_changed("Not connected")

    def _camera_devices_found(self, indexes: object) -> None:
        devices = list(indexes)
        camera = self._window.pages["camera"]
        camera.set_available_cameras(devices)
        if not self._auto_connect_camera:
            return
        if not devices:
            message = (
                "No camera was detected. In Windows Camera privacy settings, turn on "
                "Camera access and Let desktop apps access your camera, then refresh."
            )
            self._service.report_camera_error(message)
            self.refresh()
            camera.set_camera_warning(message, show_settings=True)
            return

        self._auto_connect_camera = False
        snapshot = self._service.snapshot()
        preferred = snapshot.settings.get("camera", {}).get("device_index")
        device_index = preferred if preferred in devices else devices[0]
        resolution = camera.resolution_combo.currentText()
        camera.device_combo.blockSignals(True)
        camera.device_combo.setCurrentText(str(device_index))
        camera.device_combo.blockSignals(False)
        self._service.configure_camera(str(device_index), resolution)
        self._service.request_camera(True)
        self._camera_runtime.start(
            device_index,
            resolution,
            self._service.snapshot().settings,
        )
        self.refresh()

    def _camera_status_changed(self, status: str) -> None:
        updater = getattr(self._service, "update_camera_runtime", None)
        if updater is not None:
            updater(status)
        self.refresh()

    def _camera_fps_changed(self, fps: float) -> None:
        updater = getattr(self._service, "update_camera_runtime", None)
        if updater is not None:
            # Keep a persistent no-image warning instead of restoring Connected
            # every time the FPS timer fires.
            updater(self._service.snapshot().camera_status, fps)
        self.refresh()

    def _camera_failed(self, message: str) -> None:
        reporter = getattr(self._service, "report_camera_error", None)
        if reporter is not None:
            reporter(message)
        self.refresh()
        camera_problem = any(
            word in message.casefold()
            for word in ("camera", "permission", "device", "privacy")
        )
        self._window.pages["camera"].set_camera_warning(
            message,
            show_settings=camera_problem,
        )

    def _camera_warning(self, message: str) -> None:
        if message == "Camera image recovered.":
            self._window.pages["camera"].clear_camera_warning()
            self._window.statusBar().showMessage(
                "Camera image restored.", 5000
            )
            return
        reporter = getattr(self._service, "report_runtime_warning", None)
        if reporter is not None:
            reporter(message)
        self._window.statusBar().showMessage(message, 12000)
        camera_problem = any(
            word in message.casefold()
            for word in ("camera", "permission", "privacy")
        )
        self._window.pages["camera"].set_camera_warning(
            message,
            show_settings=camera_problem,
        )

    @staticmethod
    def _open_camera_settings() -> None:
        """Open Windows camera privacy settings for desktop-app access."""
        QDesktopServices.openUrl(QUrl("ms-settings:privacy-webcam"))

    def _tracking_metrics(
        self,
        hand_count: int,
        confidence: float,
        gesture: str,
        inference_ms: float,
    ) -> None:
        updater = getattr(self._service, "update_tracking_metrics", None)
        if updater is not None:
            updater(
                hand_count,
                confidence if confidence >= 0 else None,
                gesture,
                inference_ms,
            )
        self.refresh()

    def _save_settings(self, settings: dict) -> None:
        def save() -> None:
            self._service.update_settings(settings)
            theme = settings.get("theme", settings.get("ui", {}).get("theme"))
            if theme in {"dark", "light"}:
                self._service.set_theme(theme)
                self._apply_theme(theme)

        self._run_service_action(save)

    def _set_theme(self, theme: str) -> None:
        def set_theme() -> None:
            self._service.set_theme(theme)
            self._apply_theme(theme)

        self._run_service_action(set_theme)

    def _apply_theme(self, theme: str) -> None:
        self._theme_manager.set_theme(theme)
        self._window.set_theme(theme)
        self.refresh()

    def _create_profile(self, name: str) -> None:
        self._run_service_action(lambda: self._service.create_profile(name))

    def _select_profile(self, name: str) -> None:
        self._run_service_action(lambda: self._service.select_profile(name))

    def _delete_profile(self, name: str) -> None:
        self._run_service_action(lambda: self._service.delete_profile(name))

    def _update_gestures(self, values: dict) -> None:
        self._run_service_action(lambda: self._service.update_gestures(values))

    def _clear_logs(self) -> None:
        self._run_service_action(self._service.clear_logs)

    def _export_logs(self, path: str) -> None:
        self._run_service_action(lambda: self._service.export_logs(path))

    def _run_service_action(self, action: Callable[[], None]) -> None:
        """Run a service operation and refresh, reporting recoverable failures."""
        try:
            action()
            self.refresh()
        except Exception as exc:
            self._show_error("Could not apply change", exc)

    def _show_error(self, title: str, error: Exception) -> None:
        """Present a concise error while allowing the desktop app to continue."""
        QMessageBox.warning(self._window, title, str(error))

