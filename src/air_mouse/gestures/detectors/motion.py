"""Temporal and relative-position detectors for motion-based hand gestures."""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

from air_mouse.gestures.context import GestureContext
from air_mouse.gestures.detectors.base import BaseLandmarkDetector
from air_mouse.gestures.detectors.config import GestureDetectionConfig
from air_mouse.gestures.detectors.features import (
    Finger,
    hand_size,
    normalized_distance,
)

if TYPE_CHECKING:
    from air_mouse.hand_tracking.models import Hand

SCROLL_FINGERS = (Finger.INDEX, Finger.MIDDLE)
CURLED_FINGERS = (Finger.RING, Finger.PINKY)


class CursorMovementDetector(BaseLandmarkDetector):
    """Detect a trackable hand and expose its configured cursor landmark."""

    def __init__(self, config: GestureDetectionConfig | None = None) -> None:
        """Initialize cursor selection state and inherited thresholds."""
        super().__init__(config)
        self.position: tuple[float, float] | None = None
        self.selected_hand_index: int | None = None

    def detect(self, context: GestureContext) -> float:
        """Return the best available handedness score for cursor movement."""
        hands = self.valid_hands(context)
        if not hands:
            self.position = None
            self.selected_hand_index = None
            return 0.0
        hand = max(hands, key=lambda candidate: candidate.confidence)
        point = hand.landmarks[self.config.cursor_landmark_index]
        self.position = (point.x, point.y)
        self.selected_hand_index = hand.index
        return min(max(hand.confidence, 0.0), 1.0)


class PinchDetector(BaseLandmarkDetector):
    """Detect thumb-index fingertip contact using a palm-relative distance."""

    def __init__(self, config: GestureDetectionConfig | None = None) -> None:
        """Initialize the latest pinch measurements for inspection."""
        super().__init__(config)
        self.normalized_gap: float | None = None

    def detect(self, context: GestureContext) -> float:
        """Return confidence when thumb tip and index tip are close enough."""
        scores = [self.score_hand(hand) for hand in self.valid_hands(context)]
        if not scores:
            self.normalized_gap = None
            return 0.0
        self.normalized_gap, score = max(scores, key=lambda item: item[1])
        return score

    def score_hand(self, hand: Hand) -> tuple[float, float]:
        """Return normalized tip gap and threshold-relative confidence."""
        ratio = normalized_distance(hand, 4, 8)
        if ratio <= self.config.pinch_threshold:
            score = 1.0
        elif ratio < self.config.pinch_release_threshold:
            span = self.config.pinch_release_threshold - self.config.pinch_threshold
            score = (self.config.pinch_release_threshold - ratio) / span
        else:
            score = 0.0
        return ratio, score

    def is_pinched(self, hand: Hand) -> bool:
        """Return whether the hand is inside the configured pinch threshold."""
        return normalized_distance(hand, 4, 8) <= self.config.pinch_threshold


class PinchHoldDetector(PinchDetector):
    """Detect a pinch maintained continuously for a configured duration."""

    def __init__(self, config: GestureDetectionConfig | None = None) -> None:
        """Initialize per-hand pinch start timestamps."""
        super().__init__(config)
        self._started_at: dict[int, float] = {}

    def detect(self, context: GestureContext) -> float:
        """Return confidence only after a hand has held its pinch long enough."""
        now = context.timestamp
        active_indices: set[int] = set()
        held = False
        for hand in self.valid_hands(context):
            if not self.is_pinched(hand):
                continue
            active_indices.add(hand.index)
            start = self._started_at.setdefault(hand.index, now)
            if now - start >= self.config.pinch_hold_seconds:
                held = True
        self._started_at = {
            index: start
            for index, start in self._started_at.items()
            if index in active_indices
        }
        return 1.0 if held else 0.0


class DoublePinchDetector(PinchDetector):
    """Detect two distinct pinch onsets inside a configurable time interval."""

    def __init__(self, config: GestureDetectionConfig | None = None) -> None:
        """Initialize per-hand pinch edge and timing state."""
        super().__init__(config)
        self._was_pinched: dict[int, bool] = {}
        self._last_pinch_at: dict[int, float] = {}

    def detect(self, context: GestureContext) -> float:
        """Return a one-frame confidence pulse on a valid second pinch onset."""
        now = context.timestamp
        active_indices: set[int] = set()
        emitted = False
        for hand in self.valid_hands(context):
            index = hand.index
            active_indices.add(index)
            pinched = self.is_pinched(hand)
            was_pinched = self._was_pinched.get(index, False)
            if pinched and not was_pinched:
                last = self._last_pinch_at.get(index)
                if last is not None:
                    interval = now - last
                    if (
                        self.config.double_pinch_min_interval
                        <= interval
                        <= self.config.double_pinch_max_interval
                    ):
                        emitted = True
                        self._last_pinch_at.pop(index, None)
                    else:
                        self._last_pinch_at[index] = now
                else:
                    self._last_pinch_at[index] = now
            self._was_pinched[index] = pinched

        for index in tuple(self._was_pinched):
            if index not in active_indices:
                self._was_pinched.pop(index, None)
                self._last_pinch_at.pop(index, None)
        for index, last in tuple(self._last_pinch_at.items()):
            if now - last > self.config.double_pinch_max_interval:
                self._last_pinch_at.pop(index, None)

        return 1.0 if emitted else 0.0


class TwoFingerScrollDetector(BaseLandmarkDetector):
    """Detect vertical motion while index and middle fingers are extended."""

    def __init__(self, config: GestureDetectionConfig | None = None) -> None:
        """Initialize direction, delta, and per-hand motion history."""
        super().__init__(config)
        self.direction = 0
        self.amount = 0.0
        self._last_midpoint_y: dict[int, float] = {}

    def detect(self, context: GestureContext) -> float:
        """Return confidence when a two-finger pose moves beyond its scaled deadband."""
        active: set[int] = set()
        best_score = 0.0
        best_delta = 0.0
        for hand in self.valid_hands(context):
            states = self.finger_state_detector.classify(hand)
            pose_matches = states.all_extended(SCROLL_FINGERS) and states.all_curled(
                CURLED_FINGERS
            )
            if not pose_matches:
                continue
            active.add(hand.index)
            midpoint_y = (hand.landmarks[8].y + hand.landmarks[12].y) / 2.0
            previous_y = self._last_midpoint_y.get(hand.index)
            self._last_midpoint_y[hand.index] = midpoint_y
            if previous_y is None:
                continue
            delta = (previous_y - midpoint_y) / hand_size(hand)
            score = min(abs(delta) / self.config.scroll_step_threshold, 1.0)
            if score > best_score:
                best_score = score
                best_delta = delta

        self._last_midpoint_y = {
            index: value
            for index, value in self._last_midpoint_y.items()
            if index in active
        }
        self.amount = best_delta
        self.direction = 1 if best_delta > 0 else -1 if best_delta < 0 else 0
        return best_score


class ZoomDetector(BaseLandmarkDetector):
    """Detect two pinched hands spreading apart or moving closer together."""

    def __init__(self, config: GestureDetectionConfig | None = None) -> None:
        """Initialize distance history and the latest zoom direction/amount."""
        super().__init__(config)
        self.direction: str | None = None
        self.amount = 0.0
        self._previous_distance: float | None = None

    def detect(self, context: GestureContext) -> float:
        """Return confidence from normalized change in distance between two pinches."""
        pinching_hands = [
            hand
            for hand in self.valid_hands(context)
            if normalized_distance(hand, 4, 8) <= self.config.pinch_threshold
        ]
        if len(pinching_hands) < 2:
            self._previous_distance = None
            self.direction = None
            self.amount = 0.0
            return 0.0

        first, second = pinching_hands[:2]
        first_pinch = self._pinch_center(first)
        second_pinch = self._pinch_center(second)
        scale = (hand_size(first) + hand_size(second)) / 2.0
        current_distance = math.hypot(
            first_pinch[0] - second_pinch[0],
            first_pinch[1] - second_pinch[1],
        ) / max(scale, 1e-6)
        previous = self._previous_distance
        self._previous_distance = current_distance
        if previous is None:
            return 0.0

        delta = current_distance - previous
        self.amount = delta
        self.direction = "in" if delta > 0 else "out" if delta < 0 else None
        return min(abs(delta) / self.config.zoom_step_threshold, 1.0)

    @staticmethod
    def _pinch_center(hand: Hand) -> tuple[float, float]:
        """Return the midpoint between thumb and index fingertips."""
        thumb = hand.landmarks[4]
        index = hand.landmarks[8]
        return (thumb.x + index.x) / 2.0, (thumb.y + index.y) / 2.0
