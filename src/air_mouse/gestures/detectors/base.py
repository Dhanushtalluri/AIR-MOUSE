"""Shared utilities for gesture detectors that consume Hand Landmarker output."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

from air_mouse.gestures.context import GestureContext
from air_mouse.gestures.detectors.config import GestureDetectionConfig
from air_mouse.gestures.detectors.features import FingerStateDetector
if TYPE_CHECKING:
    from air_mouse.hand_tracking.models import Hand


class BaseLandmarkDetector(ABC):
    """Base class with common hand filtering and finger-state helpers."""

    def __init__(self, config: GestureDetectionConfig | None = None) -> None:
        """Create a detector with shared configurable thresholds."""
        self.config = config or GestureDetectionConfig()
        self.finger_state_detector = FingerStateDetector(self.config)

    @abstractmethod
    def detect(self, context: GestureContext) -> float:
        """Return this detector's confidence score in [0, 1]."""

    def valid_hands(self, context: GestureContext) -> tuple[Hand, ...]:
        """Return hands whose MediaPipe handedness confidence meets the minimum."""
        return tuple(
            hand
            for hand in context.hands
            if hand.confidence >= self.config.minimum_hand_confidence
        )

