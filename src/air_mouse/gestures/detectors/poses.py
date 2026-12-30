"""Static hand-pose detectors built from joint angles and finger states."""

from air_mouse.gestures.context import GestureContext
from air_mouse.gestures.detectors.base import BaseLandmarkDetector
from air_mouse.gestures.detectors.features import (
    Finger,
    hand_size,
)

FOUR_FINGERS = (Finger.INDEX, Finger.MIDDLE, Finger.RING, Finger.PINKY)


class OpenPalmDetector(BaseLandmarkDetector):
    """Detect a hand with all five fingers extended."""

    def detect(self, context: GestureContext) -> float:
        """Return full confidence when all fingers are classified as extended."""
        for hand in self.valid_hands(context):
            states = self.finger_state_detector.classify(hand)
            if states.all_extended((Finger.THUMB, *FOUR_FINGERS)):
                return 1.0
        return 0.0


class ClosedFistDetector(BaseLandmarkDetector):
    """Detect a closed fist with all fingers curled."""

    def detect(self, context: GestureContext) -> float:
        """Return full confidence when all five fingers are classified as curled."""
        for hand in self.valid_hands(context):
            states = self.finger_state_detector.classify(hand)
            if states.all_curled((Finger.THUMB, *FOUR_FINGERS)):
                return 1.0
        return 0.0


class VictorySignDetector(BaseLandmarkDetector):
    """Detect extended index and middle fingers with curled ring and pinky."""

    def detect(self, context: GestureContext) -> float:
        """Return full confidence when the two-finger victory pose is present."""
        for hand in self.valid_hands(context):
            states = self.finger_state_detector.classify(hand)
            two_up = states.all_extended((Finger.INDEX, Finger.MIDDLE))
            two_down = states.all_curled((Finger.RING, Finger.PINKY))
            if two_up and two_down:
                return 1.0
        return 0.0


class ThumbsUpDetector(BaseLandmarkDetector):
    """Detect an extended thumb pointing upward with other fingers curled."""

    def detect(self, context: GestureContext) -> float:
        """Return full confidence for the upright thumb pose."""
        for hand in self.valid_hands(context):
            states = self.finger_state_detector.classify(hand)
            if not states.all_extended((Finger.THUMB,)):
                continue
            if not states.all_curled(FOUR_FINGERS):
                continue
            thumb_tip = hand.landmarks[4]
            thumb_mcp = hand.landmarks[2]
            vertical_margin = self.config.thumb_up_vertical_margin * hand_size(hand)
            if thumb_tip.y < thumb_mcp.y - vertical_margin:
                return 1.0
        return 0.0
