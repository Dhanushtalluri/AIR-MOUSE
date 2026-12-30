"""Qt camera runtime bridging OpenCV capture to the desktop interface."""

from __future__ import annotations

import threading
import time
import sys
from typing import Any

import cv2
from PySide6.QtCore import QObject, QThread, Signal, Slot

from air_mouse.camera import CameraConfig, CameraDiscovery, CameraManager
from air_mouse.exceptions import CameraError


class _CaptureWorker(QObject):
    """Capture frames away from the UI thread and publish them as RGB arrays."""

    frame_ready = Signal(object)
    status_changed = Signal(str)
    fps_changed = Signal(float)
    tracking_changed = Signal(int, float, str, float)
    warning = Signal(str)
    failed = Signal(str)
    finished = Signal()

    def __init__(
        self,
        config: CameraConfig,
        stop_event: threading.Event,
        settings: dict[str, Any],
    ) -> None:
        super().__init__()
        self._config = config
        self._stop_event = stop_event
        self._settings = settings

    @Slot()
    def run(self) -> None:
        manager = CameraManager(self._config)
        pipeline = None
        black_frame_count = 0
        black_warning_sent = False
        try:
            self.status_changed.emit("Connecting")
            manager.start()
            try:
                from air_mouse.ui.services.gesture_pipeline import GesturePipeline

                pipeline = GesturePipeline(self._settings)
                if pipeline.control_error:
                    self.warning.emit(pipeline.control_error)
            except Exception as error:
                self.warning.emit(f"Hand tracking could not start: {error}")
            self.status_changed.emit("Connected")

            last_metrics = time.monotonic()
            last_tracking_metrics = 0.0
            while not self._stop_event.is_set():
                frame = manager.read()
                black_frame = self._is_black_frame(frame)
                if black_frame:
                    black_frame_count += 1
                    if pipeline is not None:
                        pipeline.reset_tracking()
                    if black_frame_count >= 15 and not black_warning_sent:
                        self.status_changed.emit("Image unavailable")
                        self.warning.emit(
                            "The camera is connected but returning a black image. "
                            "Open its physical shutter, enable desktop-app camera "
                            "access in Windows Privacy settings, or check lighting."
                        )
                        black_warning_sent = True
                else:
                    black_frame_count = 0
                    if black_warning_sent:
                        self.status_changed.emit("Connected")
                        self.warning.emit("Camera image recovered.")
                        black_warning_sent = False

                if pipeline is not None and not black_frame:
                    try:
                        processed = pipeline.process(frame)
                        frame = processed.frame
                        now = time.monotonic()
                        if now - last_tracking_metrics >= 0.25:
                            self.tracking_changed.emit(
                                processed.hand_count,
                                processed.confidence
                                if processed.confidence is not None
                                else -1.0,
                                processed.gesture,
                                processed.latency_ms,
                            )
                            last_tracking_metrics = now
                        if pipeline.control_error:
                            self.warning.emit(pipeline.control_error)
                            pipeline.control_error = None
                    except Exception as error:
                        self.warning.emit(f"Hand tracking frame failed: {error}")
                        try:
                            pipeline.close()
                        except Exception as close_error:
                            self.warning.emit(
                                f"Tracking cleanup failed: {close_error}"
                            )
                        pipeline = None
                self.frame_ready.emit(frame)
                now = time.monotonic()
                if black_warning_sent and now - last_tracking_metrics >= 0.25:
                    self.tracking_changed.emit(
                        0, -1.0, "Camera image unavailable", 0.0
                    )
                    last_tracking_metrics = now
                if now - last_metrics >= 0.5:
                    self.fps_changed.emit(manager.fps)
                    last_metrics = now
        except (CameraError, OSError, RuntimeError) as error:
            self.failed.emit(str(error))
            self.status_changed.emit("Not connected")
        except Exception as error:  # Keep native capture failures from killing the UI.
            self.failed.emit(f"Camera capture failed: {error}")
            self.status_changed.emit("Not connected")
        finally:
            try:
                if pipeline is not None:
                    pipeline.close()
            except Exception as error:
                self.warning.emit(f"Tracking cleanup failed: {error}")
            try:
                manager.stop()
            except Exception as error:
                self.warning.emit(f"Camera cleanup failed: {error}")
            finally:
                self.finished.emit()

    @staticmethod
    def _is_black_frame(frame: Any) -> bool:
        """Detect a fully black sensor feed without scanning every pixel."""
        try:
            sample = frame[::32, ::32]
            return int(sample.max(initial=0)) <= 1
        except (AttributeError, TypeError, ValueError):
            return False


class CameraRuntime(QObject):
    """Discover cameras and manage one asynchronous OpenCV capture session."""

    devices_found = Signal(object)
    frame_ready = Signal(object)
    status_changed = Signal(str)
    fps_changed = Signal(float)
    tracking_changed = Signal(int, float, str, float)
    warning = Signal(str)
    failed = Signal(str)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._thread: QThread | None = None
        self._worker: _CaptureWorker | None = None
        self._stop_event: threading.Event | None = None
        self._pending_start: tuple[int | None, str, dict[str, Any]] | None = None
        self._capture_backend: int | None = (
            cv2.CAP_MSMF if sys.platform == "win32" else None
        )

    def discover(self) -> None:
        """Probe camera indexes on a short-lived worker thread."""
        threading.Thread(target=self._discover_worker, daemon=True).start()

    def _discover_worker(self) -> None:
        """Find a camera index that produces a real frame on the selected backend."""
        try:
            backends = (
                (cv2.CAP_MSMF, cv2.CAP_DSHOW)
                if sys.platform == "win32"
                else (None,)
            )
            for backend in backends:
                indexes = CameraDiscovery.find_streaming(4, backend)
                if indexes:
                    self._capture_backend = backend
                    self.devices_found.emit(indexes)
                    return

            # Keep an opened-but-blocked device selectable so the UI can explain
            # the conflict and recover when another camera app releases it.
            for backend in backends:
                indexes = CameraDiscovery.find_available(4, backend)
                if indexes:
                    self._capture_backend = backend
                    self.devices_found.emit(indexes)
                    return
            self.devices_found.emit([])
        except Exception as error:
            self.failed.emit(f"Camera discovery failed: {error}")
            self.devices_found.emit([])

    def start(
        self,
        device_index: int | None,
        resolution: str,
        settings: dict[str, Any] | None = None,
    ) -> None:
        """Start capture for an explicit camera index or automatic selection."""
        active_thread = self._thread
        if active_thread is not None and active_thread.isRunning():
            # Do not block the Qt event loop while a native driver exits. Queue the
            # latest request and let the old worker finish before opening again.
            self._pending_start = (device_index, resolution, dict(settings or {}))
            self.stop()
            return
        self._launch(device_index, resolution, settings or {})

    def _launch(
        self,
        device_index: int | None,
        resolution: str,
        settings: dict[str, Any],
    ) -> None:
        """Create a worker after the previous capture has fully released."""
        try:
            config = CameraConfig(
                camera_index=device_index,
                resolution=resolution,  # type: ignore[arg-type]
                max_devices=4,
                reconnect_attempts=3,
                reconnect_delay_seconds=0.5,
                backend=self._capture_backend,
            )
        except ValueError as error:
            self.failed.emit(str(error))
            return

        thread = QThread(self)
        stop_event = threading.Event()
        worker = _CaptureWorker(config, stop_event, settings)
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.frame_ready.connect(self.frame_ready)
        worker.status_changed.connect(self.status_changed)
        worker.fps_changed.connect(self.fps_changed)
        worker.tracking_changed.connect(self.tracking_changed)
        worker.warning.connect(self.warning)
        worker.failed.connect(self.failed)
        worker.finished.connect(thread.quit)
        thread.finished.connect(worker.deleteLater)
        thread.finished.connect(self._capture_finished)
        self._thread, self._worker, self._stop_event = thread, worker, stop_event
        thread.start()

    def stop(self) -> None:
        """Request capture shutdown without blocking the application event loop."""
        if self._stop_event is not None:
            self._stop_event.set()

    def shutdown(self) -> None:
        """Stop capture and let its worker release native camera resources."""
        thread = self._thread
        self.stop()
        if thread is not None and thread.isRunning():
            thread.quit()
            thread.wait(3000)

    @Slot()
    def _capture_finished(self) -> None:
        finished_thread = self._thread
        self._thread = None
        self._worker = None
        self._stop_event = None
        if finished_thread is not None:
            finished_thread.deleteLater()
        pending = self._pending_start
        self._pending_start = None
        if pending is not None:
            self._launch(*pending)

