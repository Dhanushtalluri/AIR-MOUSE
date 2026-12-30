"""Factory for selecting a landmark detector by stable algorithm name."""

from collections.abc import Mapping

from air_mouse.gestures.detectors.base import BaseLandmarkDetector
from air_mouse.gestures.detectors.config import GestureDetectionConfig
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

DETECTOR_TYPES: Mapping[str, type[BaseLandmarkDetector]] = {
    "cursor_movement": CursorMovementDetector,
    "pinch": PinchDetector,
    "pinch_hold": PinchHoldDetector,
    "double_pinch": DoublePinchDetector,
    "two_finger_scroll": TwoFingerScrollDetector,
    "zoom": ZoomDetector,
    "open_palm": OpenPalmDetector,
    "closed_fist": ClosedFistDetector,
    "victory": VictorySignDetector,
    "thumbs_up": ThumbsUpDetector,
}


class DetectorFactory:
    """Construct a detector by name without gesture-specific conditionals."""

    @staticmethod
    def create(
        detector_name: str,
        config: GestureDetectionConfig | None = None,
    ) -> BaseLandmarkDetector:
        """Return one configured detector by its stable algorithm name."""
        try:
            detector_type = DETECTOR_TYPES[detector_name]
        except KeyError as error:
            raise ValueError(f"Unknown gesture detector: {detector_name}") from error
        return detector_type(config)

    @staticmethod
    def create_all(
        config: GestureDetectionConfig | None = None,
    ) -> dict[str, BaseLandmarkDetector]:
        """Create independent instances of each available detector."""
        return {
            name: detector_type(config)
            for name, detector_type in DETECTOR_TYPES.items()
        }
