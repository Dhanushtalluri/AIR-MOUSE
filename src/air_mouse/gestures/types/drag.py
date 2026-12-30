"""Drag gesture type declaration."""

from air_mouse.gestures.base import BaseGesture


class DragGesture(BaseGesture):
    """Hold and move through an application-specific drag action handler."""

    gesture_id = "drag"
    default_cooldown_seconds = 0.0
    default_priority = 80
