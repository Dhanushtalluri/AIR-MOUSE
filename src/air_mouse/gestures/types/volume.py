"""Volume adjustment gesture type declaration."""

from air_mouse.gestures.base import BaseGesture


class VolumeGesture(BaseGesture):
    """Adjust system or application volume through its action handler."""

    gesture_id = "volume"
    default_cooldown_seconds = 0.1
    default_priority = 50
