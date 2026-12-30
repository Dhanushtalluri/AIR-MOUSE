"""Application control gesture type declaration."""

from air_mouse.gestures.base import BaseGesture


class ApplicationGesture(BaseGesture):
    """Trigger an application-specific command through its action handler."""

    gesture_id = "application"
    default_cooldown_seconds = 0.5
    default_priority = 75
