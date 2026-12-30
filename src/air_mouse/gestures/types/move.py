"""Move gesture type declaration."""

from air_mouse.gestures.base import BaseGesture


class MoveGesture(BaseGesture):
    """Move the pointer while a configured movement detector is active."""

    gesture_id = "move"
    default_cooldown_seconds = 0.0
    default_priority = 10
