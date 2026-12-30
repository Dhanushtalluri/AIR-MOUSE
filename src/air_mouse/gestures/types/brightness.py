"""Brightness adjustment gesture type declaration."""

from air_mouse.gestures.base import BaseGesture


class BrightnessGesture(BaseGesture):
    """Adjust display brightness through its action handler."""

    gesture_id = "brightness"
    default_cooldown_seconds = 0.1
    default_priority = 50
