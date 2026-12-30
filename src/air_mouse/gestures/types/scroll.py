"""Scroll gesture type declaration."""

from air_mouse.gestures.base import BaseGesture


class ScrollGesture(BaseGesture):
    """Scroll through an application-specific action handler."""

    gesture_id = "scroll"
    default_cooldown_seconds = 0.1
    default_priority = 60
