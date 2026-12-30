"""Screenshot gesture type declaration."""

from air_mouse.gestures.base import BaseGesture


class ScreenshotGesture(BaseGesture):
    """Capture a screenshot through an explicitly configured action handler."""

    gesture_id = "screenshot"
    default_cooldown_seconds = 1.0
    default_priority = 90
