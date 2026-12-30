"""Manage OpenCV camera lifecycle, reconnection, and RGB frame delivery."""

import logging
import time
from collections import deque
from collections.abc import Callable

import cv2
import numpy as np
from numpy.typing import NDArray

from air_mouse.camera.config import CameraConfig
from air_mouse.camera.discovery import CameraDiscovery
from air_mouse.exceptions import (
    CameraNotFoundError,
    CameraOpenError,
    CameraReadError,
)

logger = logging.getLogger(__name__)
RGBFrame = NDArray[np.uint8]
CaptureFactory = Callable[[int, int | None], cv2.VideoCapture]


class CameraManager:
    """Own a camera capture and return frames as 8-bit RGB arrays.

    The manager supports explicit device selection or automatic selection of the
    first available camera. Failed reads trigger bounded reconnect attempts.
    Use as a context manager to ensure the capture is released.
    """

    def __init__(
        self,
        config: CameraConfig | None = None,
        *,
        capture_factory: CaptureFactory | None = None,
        clock: Callable[[], float] = time.monotonic,
        sleeper: Callable[[float], None] = time.sleep,
    ) -> None:
        """Create a manager without opening camera hardware."""
        self.config = config or CameraConfig()
        self._capture_factory = capture_factory or self._default_capture_factory
        self._clock = clock
        self._sleep = sleeper
        self._capture: cv2.VideoCapture | None = None
        self._camera_index: int | None = self.config.camera_index
        self._timestamps: deque[float] = deque()
        self._fps = 0.0

    @property
    def camera_index(self) -> int | None:
        """Return the selected device index, if selection has occurred."""
        return self._camera_index

    @property
    def fps(self) -> float:
        """Return measured frames per second from recent successful reads."""
        return self._fps

    @property
    def is_open(self) -> bool:
        """Return whether the underlying capture is currently open."""
        return self._capture is not None and self._capture.isOpened()

    @staticmethod
    def available_cameras(
        max_devices: int = 10,
        backend: int | None = None,
    ) -> list[int]:
        """Return indexes of cameras OpenCV can open."""
        return CameraDiscovery.find_available(max_devices, backend)

    def start(self) -> None:
        """Select and open the configured camera at the requested resolution."""
        if self.is_open:
            return

        index = self._select_camera()
        self._open(index)

    def read(self) -> RGBFrame:
        """Read the next frame and return it in RGB channel order.

        Raises:
            CameraReadError: If capture fails after configured reconnect attempts.
        """
        if not self.is_open:
            self.start()

        assert self._capture is not None
        success, frame_bgr = self._capture.read()
        if not success or frame_bgr is None:
            logger.warning("Frame read failed; attempting camera reconnect.")
            self._reconnect()
            assert self._capture is not None
            success, frame_bgr = self._capture.read()

        if not success or frame_bgr is None:
            raise CameraReadError(
                f"Unable to read a frame from camera {self._camera_index}."
            )

        self._record_frame_time()
        try:
            return cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        except cv2.error as error:
            raise CameraReadError(
                "OpenCV could not convert the frame to RGB."
            ) from error

    def stop(self) -> None:
        """Release the active capture and reset FPS measurement state."""
        if self._capture is not None:
            self._capture.release()
            self._capture = None
        self._timestamps.clear()
        self._fps = 0.0

    def __enter__(self) -> "CameraManager":
        """Open the camera when entering a context manager."""
        self.start()
        return self

    def __exit__(self, *_: object) -> None:
        """Release the camera when leaving a context manager."""
        self.stop()

    def _select_camera(self) -> int:
        """Resolve explicit selection or discover the first available device."""
        if self.config.camera_index is not None:
            return self.config.camera_index

        cameras = CameraDiscovery.from_config(self.config)
        if not cameras:
            last_index = self.config.max_devices - 1
            raise CameraNotFoundError(
                f"No available camera found among indexes 0-{last_index}."
            )
        return cameras[0]

    def _open(self, index: int) -> None:
        """Open and configure a camera, raising a typed error on failure."""
        self._release_capture()
        try:
            capture = self._capture_factory(index, self.config.backend)
        except (cv2.error, OSError) as error:
            raise CameraOpenError(f"Could not open camera {index}.") from error

        if not capture.isOpened():
            capture.release()
            raise CameraOpenError(f"Camera {index} could not be opened.")

        width, height = self.config.frame_size
        try:
            width_set = capture.set(cv2.CAP_PROP_FRAME_WIDTH, width)
            height_set = capture.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
            capture.set(cv2.CAP_PROP_FPS, self.config.frames_per_second)
        except cv2.error as error:
            capture.release()
            raise CameraOpenError(
                f"Could not configure camera {index} capture settings."
            ) from error
        if not width_set or not height_set:
            logger.warning(
                "Camera %d did not confirm the requested %dx%d resolution.",
                index,
                width,
                height,
            )
        self._capture = capture
        self._camera_index = index
        logger.info(
            "Opened camera %d at requested %s (%dx%d)",
            index,
            self.config.resolution,
            width,
            height,
        )

    def _reconnect(self) -> None:
        """Reopen the selected device up to the configured number of attempts."""
        index = self._camera_index
        if index is None:
            raise CameraReadError("Cannot reconnect because no camera is selected.")

        self._release_capture()
        self._timestamps.clear()
        self._fps = 0.0
        last_error: Exception | None = None
        for attempt in range(1, self.config.reconnect_attempts + 1):
            if self.config.reconnect_delay_seconds:
                self._sleep(self.config.reconnect_delay_seconds)
            try:
                self._open(index)
                logger.info("Reconnected to camera %d (attempt %d)", index, attempt)
                return
            except CameraOpenError as error:
                last_error = error
                logger.warning(
                    "Camera reconnect attempt %d/%d failed: %s",
                    attempt,
                    self.config.reconnect_attempts,
                    error,
                )

        message = f"Camera {index} disconnected and could not be reopened."
        raise CameraReadError(message) from last_error

    def _record_frame_time(self) -> None:
        """Update measured FPS from timestamps in a rolling two-second window."""
        now = self._clock()
        self._timestamps.append(now)
        cutoff = now - 2.0
        while len(self._timestamps) > 2 and self._timestamps[0] < cutoff:
            self._timestamps.popleft()

        if len(self._timestamps) >= 2:
            elapsed = self._timestamps[-1] - self._timestamps[0]
            self._fps = (len(self._timestamps) - 1) / elapsed if elapsed > 0 else 0.0
        else:
            self._fps = 0.0

    def _release_capture(self) -> None:
        """Release the capture handle if one is currently held."""
        if self._capture is not None:
            self._capture.release()
            self._capture = None

    @staticmethod
    def _default_capture_factory(index: int, backend: int | None) -> cv2.VideoCapture:
        """Construct an OpenCV capture for the requested device and backend."""
        if backend is None:
            return cv2.VideoCapture(index)
        return cv2.VideoCapture(index, backend)
