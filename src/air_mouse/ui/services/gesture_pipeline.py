"""On-device hand tracking and mouse-control pipeline for live camera frames."""

from __future__ import annotations

from dataclasses import dataclass
import time
from typing import Any

import cv2
import numpy as np
from numpy.typing import NDArray

from air_mouse.controls import MouseController
from air_mouse.cursor import CursorConfig, CursorMapper
from air_mouse.gestures.context import GestureContext
from air_mouse.gestures.detectors.config import GestureDetectionConfig
from air_mouse.gestures.detectors.features import normalized_distance
from air_mouse.gestures.detectors.motion import (
    PinchDetector,
    TwoFingerScrollDetector,
)
from air_mouse.gestures.detectors.poses import (
    ClosedFistDetector,
    OpenPalmDetector,
    ThumbsUpDetector,
    VictorySignDetector,
)
from air_mouse.hand_tracking import HandTracker


@dataclass(frozen=True, slots=True)
class GestureFrame:
    """Processed camera frame and the tracking data shown by the desktop UI."""

    frame: NDArray[np.uint8]
    hand_count: int
    confidence: float | None
    gesture: str
    latency_ms: float


class GesturePipeline:
    """Detect hand landmarks and apply configured cursor, click, and scroll input.

    Camera frames are mirrored for a natural selfie-style preview. Hand loss resets
    cursor history and releases a held drag button, avoiding a stuck mouse button.
    All processing occurs on the camera worker thread.

    Cursor position is computed as a weighted blend of the index-fingertip (primary,
    weight 0.75) and middle-fingertip (secondary, weight 0.25) landmarks so that small
    index-finger tremors are damped by the adjacent finger without adding visible lag.
    """

    def __init__(self, settings: dict[str, Any]) -> None:
        """Load the configured model and set up independent gesture detectors."""
        tracking = settings.get("hand_tracking", {})
        detection = GestureDetectionConfig.from_mapping(
            settings.get("gesture_detection", {})
        )
        self._tracker = HandTracker(
            model_path=tracking.get("model_path", "models/hand_landmarker.task"),
            num_hands=int(tracking.get("num_hands", 2)),
            min_hand_detection_confidence=float(
                tracking.get("min_hand_detection_confidence", 0.5)
            ),
            min_hand_presence_confidence=float(
                tracking.get("min_hand_presence_confidence", 0.5)
            ),
            min_tracking_confidence=float(
                tracking.get("min_tracking_confidence", 0.5)
            ),
        )
        self._pinch = PinchDetector(detection)
        self._scroll = TwoFingerScrollDetector(detection)
        self._poses = (
            ("Open palm", OpenPalmDetector(detection)),
            ("Closed fist", ClosedFistDetector(detection)),
            ("Victory", VictorySignDetector(detection)),
            ("Thumbs up", ThumbsUpDetector(detection)),
        )
        self._hold_seconds = detection.pinch_hold_seconds
        self._cursor_landmark_index = detection.cursor_landmark_index
        self._cursor_enabled = bool(
            settings.get("gesture_engine", {})
            .get("gestures", {})
            .get("move", {})
            .get("enabled", True)
        )
        self._click_enabled = bool(
            settings.get("gesture_engine", {})
            .get("gestures", {})
            .get("click", {})
            .get("enabled", True)
        )
        self._scroll_enabled = bool(
            settings.get("gesture_engine", {})
            .get("gestures", {})
            .get("scroll", {})
            .get("enabled", True)
        )
        self._mapper: CursorMapper | None = None
        self._mouse: MouseController | None = None
        self.control_error: str | None = None
        if bool(settings.get("input", {}).get("enabled", False)):
            try:
                self._mapper = CursorMapper(
                    self._cursor_config(settings.get("cursor", {}))
                )
                self._mapper.validate_cursor_access()
            except Exception as error:
                self.control_error = f"Mouse control is unavailable: {error}"
            try:
                self._mouse = MouseController()
            except Exception as error:
                self.control_error = (
                    self.control_error
                    or f"Mouse control is unavailable: {error}"
                )

        self._was_pinched = False
        self._pinch_started_at: float | None = None
        self._dragging = False
        self._scroll_remainder = 0.0
        self._last_error: str | None = None
        # Landmark weights for cursor blending: index tip (8) + middle tip (12)
        self._cursor_weights: tuple[tuple[int, float], ...] = ((8, 0.75), (12, 0.25))

    @staticmethod
    def _cursor_config(values: dict[str, Any]) -> CursorConfig:
        """Use the primary monitor if a saved monitor index is no longer valid."""
        config = CursorConfig.from_mapping(values)
        try:
            from screeninfo import get_monitors

            monitors = get_monitors()
            if config.monitor_index >= len(monitors):
                from dataclasses import replace

                return replace(config, monitor_index=0)
        except Exception:
            # CursorMapper will report a useful error if monitor enumeration fails.
            pass
        return config

    def process(self, frame_rgb: NDArray[np.uint8]) -> GestureFrame:
        """Track a frame, update mouse actions, and return an annotated image."""
        started = time.perf_counter()
        mirrored = cv2.flip(frame_rgb, 1)
        hands = self._tracker.detect(mirrored)
        timestamp = time.monotonic()
        context = GestureContext(tuple(hands), timestamp)
        confidence = max((hand.confidence for hand in hands), default=None)
        gesture = "No hand"

        if hands:
            hand = max(hands, key=lambda candidate: candidate.confidence)
            if self._cursor_enabled and self._mapper is not None:
                try:
                    # Weighted blend of index + middle fingertips for stable tracking
                    cx = sum(
                        hand.landmarks[idx].x * w
                        for idx, w in self._cursor_weights
                    )
                    cy = sum(
                        hand.landmarks[idx].y * w
                        for idx, w in self._cursor_weights
                    )
                    # Clamp to [0, 1] after blending
                    cx = min(max(cx, 0.0), 1.0)
                    cy = min(max(cy, 0.0), 1.0)
                    self._mapper.move_cursor(cx, cy, timestamp)
                except Exception as error:
                    self._record_control_error(error)

            self._pinch.detect(context)
            pinched = normalized_distance(hand, 4, 8) <= self._pinch.config.pinch_threshold
            if self._click_enabled and self._mouse is not None:
                gesture = self._update_pinch(pinched, timestamp)
            if self._scroll_enabled and self._mouse is not None:
                scroll_score = self._scroll.detect(context)
                if scroll_score >= 0.12:
                    gesture = "Scroll"
                    # Fractional accumulator for smooth sub-step scrolling
                    self._scroll_remainder += self._scroll.amount * 22.0
                    steps = int(self._scroll_remainder)
                    if steps:
                        try:
                            self._mouse.vertical_scroll(steps)
                            self._scroll_remainder -= steps
                        except Exception as error:
                            self._record_control_error(error)
            if gesture in {"No hand", "Move"}:
                gesture = self._read_pose(context) or "Move"
        else:
            self._on_tracking_lost()

        annotated = self._tracker.draw(mirrored, hands)
        latency_ms = (time.perf_counter() - started) * 1000.0
        return GestureFrame(annotated, len(hands), confidence, gesture, latency_ms)

    def close(self) -> None:
        """Release native model and mouse resources, including an active drag."""
        self._release_drag()
        self._tracker.close()
        if self._mouse is not None:
            self._mouse.close()

    def reset_tracking(self) -> None:
        """Clear cursor and gesture state when the camera feed becomes unusable."""
        self._on_tracking_lost()

    def _update_pinch(self, pinched: bool, now: float) -> str:
        """Turn a short pinch into a click and a sustained pinch into a drag."""
        if pinched and not self._was_pinched:
            self._pinch_started_at = now
        if pinched and self._pinch_started_at is not None:
            if now - self._pinch_started_at >= self._hold_seconds and not self._dragging:
                try:
                    self._mouse.mouse_down()
                    self._dragging = True
                except Exception as error:
                    self._record_control_error(error)
            self._was_pinched = True
            return "Drag" if self._dragging else "Pinch"

        if not pinched and self._was_pinched:
            elapsed = now - (self._pinch_started_at or now)
            if self._dragging:
                self._release_drag()
                gesture = "Drag"
            elif elapsed < self._hold_seconds:
                try:
                    self._mouse.left_click()
                    gesture = "Click"
                except Exception as error:
                    self._record_control_error(error)
                    gesture = "Pinch"
            else:
                gesture = "Pinch"
            self._pinch_started_at = None
            self._was_pinched = False
            return gesture
        self._was_pinched = pinched
        return "Pinch" if pinched else "Move"

    def _read_pose(self, context: GestureContext) -> str | None:
        """Return the first recognized non-action hand pose for UI feedback."""
        for label, detector in self._poses:
            try:
                if detector.detect(context) > 0.0:
                    return label
            except (ValueError, IndexError):
                continue
        return None

    def _on_tracking_lost(self) -> None:
        """Reset motion state and release any held input after hand loss."""
        if self._mapper is not None:
            self._mapper.reset()
        self._release_drag()
        self._was_pinched = False
        self._pinch_started_at = None
        self._scroll_remainder = 0.0

    def _release_drag(self) -> None:
        """Release a button held by a sustained pinch, if any."""
        if self._dragging and self._mouse is not None:
            try:
                self._mouse.mouse_up()
            except Exception as error:
                self._record_control_error(error)
            self._dragging = False

    def _record_control_error(self, error: Exception) -> None:
        """Keep the first actionable OS input failure for one-time reporting."""
        if self._last_error is None:
            self._last_error = str(error)
            self.control_error = f"Mouse control error: {error}"
