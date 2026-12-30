"""Configurable MediaPipe landmark-based gesture detectors."""

from air_mouse.gestures.detectors.base import BaseLandmarkDetector
from air_mouse.gestures.detectors.config import GestureDetectionConfig
from air_mouse.gestures.detectors.factory import DetectorFactory
from air_mouse.gestures.detectors.features import (
    Finger,
    FingerPose,
    FingerStateDetector,
    FingerStates,
    angle_degrees,
    distance,
    hand_size,
    normalized_distance,
)
from air_mouse.gestures.detectors.motion import (
    CursorMovementDetector,
    DoublePinchDetector,
    PinchDetector,
    PinchHoldDetector,
    TwoFingerScrollDetector,
    ZoomDetector,
)
from air_mouse.gestures.detectors.poses import (
    ClosedFistDetector,
    OpenPalmDetector,
    ThumbsUpDetector,
    VictorySignDetector,
)

__all__ = [
    "BaseLandmarkDetector",
    "ClosedFistDetector",
    "CursorMovementDetector",
    "DetectorFactory",
    "DoublePinchDetector",
    "Finger",
    "FingerPose",
    "FingerStateDetector",
    "FingerStates",
    "GestureDetectionConfig",
    "OpenPalmDetector",
    "PinchDetector",
    "PinchHoldDetector",
    "ThumbsUpDetector",
    "TwoFingerScrollDetector",
    "VictorySignDetector",
    "ZoomDetector",
    "angle_degrees",
    "distance",
    "hand_size",
    "normalized_distance",
]
