"""OpenCV-based discovery of available camera devices."""

import logging

import cv2

from air_mouse.camera.config import CameraConfig

logger = logging.getLogger(__name__)


class CameraDiscovery:
    """Find camera indexes that OpenCV can open."""

    @staticmethod
    def find_available(
        max_devices: int = 10,
        backend: int | None = None,
    ) -> list[int]:
        """Return available camera indexes in ascending order.

        Each probe is released immediately. Individual backend failures are logged
        and skipped so one unavailable index does not prevent discovery of others.
        """
        if max_devices <= 0:
            raise ValueError("max_devices must be greater than zero.")

        available: list[int] = []
        for index in range(max_devices):
            capture: cv2.VideoCapture | None = None
            try:
                capture = CameraDiscovery._open_capture(index, backend)
                if capture.isOpened():
                    available.append(index)
            except cv2.error:
                logger.debug("Camera probe failed for index %s", index, exc_info=True)
            finally:
                if capture is not None:
                    capture.release()
        return available

    @staticmethod
    def find_streaming(
        max_devices: int = 10,
        backend: int | None = None,
    ) -> list[int]:
        """Find indexes that can return a visible frame, not merely open a handle.

        Some Windows camera drivers expose virtual or reserved indexes that report
        ``isOpened()`` while delivering only black frames. Probing one frame keeps
        those indexes from being selected ahead of the physical camera.
        """
        if max_devices <= 0:
            raise ValueError("max_devices must be greater than zero.")

        streaming: list[int] = []
        for index in range(max_devices):
            capture: cv2.VideoCapture | None = None
            try:
                capture = CameraDiscovery._open_capture(index, backend)
                if not capture.isOpened():
                    continue
                success, frame = capture.read()
                if not success or frame is None or frame.size == 0:
                    continue
                sample = frame[::32, ::32]
                if int(sample.max(initial=0)) > 1:
                    streaming.append(index)
            except (cv2.error, AttributeError, TypeError, ValueError):
                logger.debug(
                    "Camera stream probe failed for index %s",
                    index,
                    exc_info=True,
                )
            finally:
                if capture is not None:
                    capture.release()
        return streaming

    @staticmethod
    def _open_capture(index: int, backend: int | None) -> cv2.VideoCapture:
        """Open a device using a selected backend or OpenCV's automatic backend."""
        if backend is None:
            return cv2.VideoCapture(index)
        return cv2.VideoCapture(index, backend)

    @staticmethod
    def from_config(config: CameraConfig) -> list[int]:
        """Discover using the device limit and backend from ``config``."""
        return CameraDiscovery.find_available(config.max_devices, config.backend)
