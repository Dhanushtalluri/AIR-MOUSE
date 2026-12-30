"""Zoom gesture type declaration."""

from air_mouse.gestures.base import BaseGesture


class ZoomGesture(BaseGesture):
    """Zoom through an application-specific action handler."""

    gesture_id = "zoom"
    default_cooldown_seconds = 0.1
    default_priority = 65
