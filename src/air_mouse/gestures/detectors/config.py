"""Configurable thresholds for landmark gesture detection."""

import math
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class GestureDetectionConfig:
    """Algorithm thresholds; distances are expressed relative to palm width."""

    pinch_threshold: float = 0.35
    pinch_release_threshold: float = 0.5
    pinch_hold_seconds: float = 0.45
    double_pinch_min_interval: float = 0.08
    double_pinch_max_interval: float = 0.45
    finger_extension_angle: float = 150.0
    finger_curl_angle: float = 125.0
    thumb_extension_angle: float = 130.0
    thumb_curl_angle: float = 115.0
    thumb_up_vertical_margin: float = 0.2
    scroll_step_threshold: float = 0.025
    zoom_step_threshold: float = 0.04
    minimum_hand_confidence: float = 0.2
    cursor_landmark_index: int = 8

    def __post_init__(self) -> None:
        """Validate all distance, angle, confidence, and timing values."""
        positive = {
            "pinch_threshold": self.pinch_threshold,
            "pinch_release_threshold": self.pinch_release_threshold,
            "pinch_hold_seconds": self.pinch_hold_seconds,
            "double_pinch_max_interval": self.double_pinch_max_interval,
            "scroll_step_threshold": self.scroll_step_threshold,
            "zoom_step_threshold": self.zoom_step_threshold,
        }
        for name, value in positive.items():
            if not math.isfinite(value) or value <= 0:
                raise ValueError(f"{name} must be finite and greater than zero.")
        if self.pinch_release_threshold <= self.pinch_threshold:
            raise ValueError(
                "pinch_release_threshold must exceed pinch_threshold for hysteresis."
            )
        if (
            not math.isfinite(self.double_pinch_min_interval)
            or self.double_pinch_min_interval < 0
            or self.double_pinch_min_interval >= self.double_pinch_max_interval
        ):
            raise ValueError("Double-pinch interval limits are invalid.")
        if not 0 < self.finger_curl_angle < self.finger_extension_angle < 180:
            raise ValueError(
                "Finger angle thresholds must satisfy 0 < curl < extend < 180."
            )
        if not 0 < self.thumb_curl_angle < self.thumb_extension_angle < 180:
            raise ValueError(
                "Thumb angle thresholds must satisfy 0 < curl < extend < 180."
            )
        if (
            not math.isfinite(self.thumb_up_vertical_margin)
            or self.thumb_up_vertical_margin < 0
        ):
            raise ValueError(
                "thumb_up_vertical_margin must be finite and non-negative."
            )
        if not 0.0 <= self.minimum_hand_confidence <= 1.0:
            raise ValueError("minimum_hand_confidence must be in [0, 1].")
        if not 0 <= self.cursor_landmark_index < 21:
            raise ValueError("cursor_landmark_index must be between 0 and 20.")

    @classmethod
    def from_mapping(cls, values: Mapping[str, Any]) -> "GestureDetectionConfig":
        """Load detector thresholds from the ``gesture_detection`` settings section."""
        return cls(
            **{
                key: values[key]
                for key in cls.__dataclass_fields__
                if key in values
            }
        )
