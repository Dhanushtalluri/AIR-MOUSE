"""Double-click gesture type declaration."""

from air_mouse.gestures.base import BaseGesture


class DoubleClickGesture(BaseGesture):
    """Perform a double click through its configured action handler."""

    gesture_id = "double_click"
    default_cooldown_seconds = 0.5
    default_priority = 85
