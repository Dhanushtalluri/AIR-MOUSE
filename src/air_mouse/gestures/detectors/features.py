"""Landmark geometry and finger-pose feature extraction."""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import Enum
from typing import TYPE_CHECKING

from air_mouse.gestures.detectors.config import GestureDetectionConfig

if TYPE_CHECKING:
    from air_mouse.hand_tracking.models import Hand, Landmark

MIN_HAND_SCALE = 1e-6


class Finger(str, Enum):
    """Finger names used in hand-pose descriptions."""

    THUMB = "thumb"
    INDEX = "index"
    MIDDLE = "middle"
    RING = "ring"
    PINKY = "pinky"


class FingerPose(str, Enum):
    """Coarse pose class derived from a finger joint angle."""

    EXTENDED = "extended"
    CURLED = "curled"
    BENT = "bent"


@dataclass(frozen=True, slots=True)
class FingerStates:
    """Detected pose for each of the five fingers."""

    thumb: FingerPose
    index: FingerPose
    middle: FingerPose
    ring: FingerPose
    pinky: FingerPose

    def pose(self, finger: Finger) -> FingerPose:
        """Return the pose classification for ``finger``."""
        return getattr(self, finger.value)

    def all_extended(self, fingers: tuple[Finger, ...]) -> bool:
        """Return whether each requested finger is extended."""
        return all(self.pose(finger) is FingerPose.EXTENDED for finger in fingers)

    def all_curled(self, fingers: tuple[Finger, ...]) -> bool:
        """Return whether each requested finger is curled."""
        return all(self.pose(finger) is FingerPose.CURLED for finger in fingers)


def distance(
    first: Landmark,
    second: Landmark,
    *,
    include_depth: bool = False,
) -> float:
    """Return Euclidean landmark distance in normalized image coordinates.

    Depth is omitted by default because MediaPipe's z is relative to the hand and
    has different interpretation from normalized screen x/y.
    """
    dx = first.x - second.x
    dy = first.y - second.y
    if include_depth:
        dz = first.z - second.z
        return math.sqrt(dx * dx + dy * dy + dz * dz)
    return math.hypot(dx, dy)


def angle_degrees(first: Landmark, vertex: Landmark, last: Landmark) -> float:
    """Return the joint angle in degrees, with a straight limb near 180 degrees."""
    ax = first.x - vertex.x
    ay = first.y - vertex.y
    bx = last.x - vertex.x
    by = last.y - vertex.y
    magnitude = math.hypot(ax, ay) * math.hypot(bx, by)
    if magnitude <= MIN_HAND_SCALE:
        return 0.0
    cosine = max(-1.0, min(1.0, (ax * bx + ay * by) / magnitude))
    return math.degrees(math.acos(cosine))


def hand_size(hand: Hand) -> float:
    """Estimate hand scale from index-to-pinky MCP palm width."""
    return max(distance(hand.landmarks[5], hand.landmarks[17]), MIN_HAND_SCALE)


def normalized_distance(hand: Hand, first_index: int, second_index: int) -> float:
    """Return distance between two landmarks divided by that hand's palm width."""
    landmark_distance = distance(
        hand.landmarks[first_index],
        hand.landmarks[second_index],
    )
    return landmark_distance / hand_size(hand)


class FingerStateDetector:
    """Classify finger extension and curl from normalized joint geometry."""

    _FINGER_JOINTS: dict[Finger, tuple[int, int, int]] = {
        Finger.INDEX: (5, 6, 7),
        Finger.MIDDLE: (9, 10, 11),
        Finger.RING: (13, 14, 15),
        Finger.PINKY: (17, 18, 19),
    }

    def __init__(self, config: GestureDetectionConfig | None = None) -> None:
        """Create a classifier with configurable extension and curl angles."""
        self.config = config or GestureDetectionConfig()

    def classify(self, hand: Hand) -> FingerStates:
        """Return pose classes for thumb, index, middle, ring, and pinky."""
        non_thumb = {
            finger: self._classify_angle(
                angle_degrees(
                    hand.landmarks[joints[0]],
                    hand.landmarks[joints[1]],
                    hand.landmarks[joints[2]],
                ),
                self.config.finger_extension_angle,
                self.config.finger_curl_angle,
            )
            for finger, joints in self._FINGER_JOINTS.items()
        }
        thumb_angle = angle_degrees(
            hand.landmarks[1],
            hand.landmarks[2],
            hand.landmarks[3],
        )
        thumb = self._classify_angle(
            thumb_angle,
            self.config.thumb_extension_angle,
            self.config.thumb_curl_angle,
        )
        return FingerStates(
            thumb=thumb,
            index=non_thumb[Finger.INDEX],
            middle=non_thumb[Finger.MIDDLE],
            ring=non_thumb[Finger.RING],
            pinky=non_thumb[Finger.PINKY],
        )

    @staticmethod
    def _classify_angle(
        angle: float,
        extension_threshold: float,
        curl_threshold: float,
    ) -> FingerPose:
        """Map a joint angle to extended, curled, or intermediate bent state."""
        if angle >= extension_threshold:
            return FingerPose.EXTENDED
        if angle <= curl_threshold:
            return FingerPose.CURLED
        return FingerPose.BENT
