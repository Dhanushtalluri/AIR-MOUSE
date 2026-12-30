"""Isolated camera configuration, discovery, capture, and recovery tests."""

from __future__ import annotations

import cv2
import numpy as np
import pytest

import air_mouse.camera.manager as camera_module
from air_mouse.camera import CameraConfig, CameraDiscovery, CameraManager
from air_mouse.exceptions import (
    CameraNotFoundError,
    CameraOpenError,
    CameraReadError,
)


class FakeCapture:
    """Minimal OpenCV capture substitute with controllable read outcomes."""

    def __init__(
        self,
        *,
        opened: bool = True,
        frames: list[np.ndarray | None] | None = None,
    ) -> None:
        self.opened = opened
        self.frames = list(frames or [])
        self.released = False
        self.properties: dict[int, float] = {}

    def isOpened(self) -> bool:
        return self.opened and not self.released

    def read(self) -> tuple[bool, np.ndarray | None]:
        if not self.frames:
            return False, None
        frame = self.frames.pop(0)
        return frame is not None, frame

    def set(self, property_id: int, value: float) -> bool:
        self.properties[property_id] = value
        return True

    def release(self) -> None:
        self.released = True


def test_camera_config_maps_resolution_and_yaml_mapping() -> None:
    config = CameraConfig.from_mapping(
        {"device_index": 2, "resolution": "1080p", "frames_per_second": 60}
    )
    assert config.camera_index == 2
    assert config.frame_size == (1920, 1080)
    assert CameraConfig().frame_size == (1280, 720)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"camera_index": -1},
        {"resolution": "4k"},
        {"frames_per_second": 0},
        {"max_devices": 0},
        {"reconnect_attempts": -1},
        {"reconnect_delay_seconds": -0.1},
    ],
)
def test_invalid_camera_configuration_is_rejected(kwargs: dict[str, object]) -> None:
    with pytest.raises(ValueError):
        CameraConfig(**kwargs)


def test_discovery_probes_releases_and_skips_cv_errors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captures: list[FakeCapture] = []

    def open_camera(index: int, *_: object) -> FakeCapture:
        if index == 1:
            raise cv2.error("unavailable backend")
        capture = FakeCapture(opened=index == 0)
        captures.append(capture)
        return capture

    monkeypatch.setattr(cv2, "VideoCapture", open_camera)
    assert CameraDiscovery.find_available(3) == [0]
    assert all(capture.released for capture in captures)
    with pytest.raises(ValueError):
        CameraDiscovery.find_available(0)


def test_discovery_uses_configured_backend(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[int, int | None]] = []

    def open_camera(index: int, backend: int | None) -> FakeCapture:
        calls.append((index, backend))
        return FakeCapture(opened=False)

    monkeypatch.setattr(cv2, "VideoCapture", open_camera)
    config = CameraConfig(max_devices=2, backend=42)
    assert CameraDiscovery.from_config(config) == []
    assert calls == [(0, 42), (1, 42)]


def test_camera_returns_rgb_and_measures_fps() -> None:
    bgr = np.zeros((2, 2, 3), dtype=np.uint8)
    bgr[:, :] = (10, 20, 30)
    capture = FakeCapture(frames=[bgr, bgr])
    times = iter((1.0, 1.5))
    manager = CameraManager(
        CameraConfig(camera_index=4),
        capture_factory=lambda *_: capture,  # type: ignore[arg-type]
        clock=lambda: next(times),
    )

    first = manager.read()
    second = manager.read()
    assert first[0, 0].tolist() == [30, 20, 10]
    assert second.shape == (2, 2, 3)
    assert manager.fps == pytest.approx(2.0)
    assert manager.camera_index == 4
    manager.stop()
    assert capture.released
    assert manager.fps == 0.0


def test_camera_auto_selects_first_available(monkeypatch: pytest.MonkeyPatch) -> None:
    capture = FakeCapture(frames=[np.zeros((1, 1, 3), dtype=np.uint8)])
    monkeypatch.setattr(CameraDiscovery, "from_config", lambda _config: [2, 3])
    manager = CameraManager(
        CameraConfig(), capture_factory=lambda *_: capture  # type: ignore[arg-type]
    )
    manager.start()
    assert manager.camera_index == 2
    assert manager.is_open
    manager.stop()


def test_camera_missing_and_failed_open_raise_specific_errors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(CameraDiscovery, "from_config", lambda _config: [])
    missing = CameraManager(CameraConfig(max_devices=2))
    with pytest.raises(CameraNotFoundError):
        missing.start()

    failed = CameraManager(
        CameraConfig(camera_index=0),
        capture_factory=lambda *_: FakeCapture(opened=False),  # type: ignore[arg-type]
    )
    with pytest.raises(CameraOpenError):
        failed.start()


def test_failed_read_reconnects_and_retries() -> None:
    lost = FakeCapture(frames=[None])
    restored_frame = np.full((2, 2, 3), 9, dtype=np.uint8)
    restored = FakeCapture(frames=[restored_frame])
    captures = iter((lost, restored))
    manager = CameraManager(
        CameraConfig(camera_index=0, reconnect_attempts=1, reconnect_delay_seconds=0),
        capture_factory=lambda *_: next(captures),  # type: ignore[arg-type]
        sleeper=lambda _delay: None,
    )
    result = manager.read()
    assert result[0, 0].tolist() == [9, 9, 9]
    assert lost.released
    manager.stop()


def test_reconnect_exhaustion_raises_camera_read_error() -> None:
    initial = FakeCapture(frames=[None])
    disconnected = FakeCapture(opened=False)
    manager = CameraManager(
        CameraConfig(camera_index=0, reconnect_attempts=1, reconnect_delay_seconds=0),
        capture_factory=(
            lambda *_: initial if not initial.released else disconnected
        ),  # type: ignore[arg-type]
    )
    with pytest.raises(CameraReadError):
        manager.read()


def test_context_manager_releases_capture() -> None:
    capture = FakeCapture(frames=[np.zeros((1, 1, 3), dtype=np.uint8)])
    manager = CameraManager(
        CameraConfig(camera_index=0),
        capture_factory=lambda *_: capture,  # type: ignore[arg-type]
    )
    with manager as active:
        assert active is manager
        manager.read()
    assert capture.released


def test_rgb_conversion_error_is_wrapped(monkeypatch: pytest.MonkeyPatch) -> None:
    capture = FakeCapture(frames=[np.zeros((1, 1, 3), dtype=np.uint8)])
    manager = CameraManager(
        CameraConfig(camera_index=0),
        capture_factory=lambda *_: capture,  # type: ignore[arg-type]
    )

    def fail_conversion(*_args: object) -> np.ndarray:
        raise cv2.error("bad pixel format")

    monkeypatch.setattr(camera_module.cv2, "cvtColor", fail_conversion)
    with pytest.raises(CameraReadError, match="convert"):
        manager.read()
    manager.stop()


def test_reconnect_read_failure_and_zero_retries_are_reported() -> None:
    initial = FakeCapture(frames=[None])
    reopened = FakeCapture(frames=[None])
    manager = CameraManager(
        CameraConfig(camera_index=0, reconnect_attempts=1, reconnect_delay_seconds=0),
        capture_factory=(
            lambda *_: initial if not initial.released else reopened
        ),  # type: ignore[arg-type]
    )
    with pytest.raises(CameraReadError):
        manager.read()

    no_retries = FakeCapture(frames=[None])
    manager = CameraManager(
        CameraConfig(camera_index=0, reconnect_attempts=0),
        capture_factory=lambda *_: no_retries,  # type: ignore[arg-type]
    )
    with pytest.raises(CameraReadError, match="could not be reopened"):
        manager.read()

