"""Secondary click gesture type declaration."""

from air_mouse.gestures.base import BaseGesture


class RightClickGesture(BaseGesture):
    """Perform a secondary click through its configured action handler."""

    gesture_id = "right_click"
    default_cooldown_seconds = 0.35
    default_priority = 70
