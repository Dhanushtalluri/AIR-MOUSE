"""Primary click gesture type declaration."""

from air_mouse.gestures.base import BaseGesture


class ClickGesture(BaseGesture):
    """Perform a primary click through its configured action handler."""

    gesture_id = "click"
    default_cooldown_seconds = 0.25
    default_priority = 70
