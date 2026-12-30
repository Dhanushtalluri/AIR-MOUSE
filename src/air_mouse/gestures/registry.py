"""Gesture registry for stable identifiers and polymorphic evaluation."""

from collections.abc import Iterable

from air_mouse.gestures.base import BaseGesture


class GestureRegistry:
    """Store gesture instances by identifier without type-specific conditionals."""

    def __init__(self, gestures: Iterable[BaseGesture] = ()) -> None:
        """Create a registry and add any supplied gesture instances."""
        self._gestures: dict[str, BaseGesture] = {}
        for gesture in gestures:
            self.register(gesture)

    def register(self, gesture: BaseGesture) -> None:
        """Add a gesture, rejecting duplicate identifiers."""
        if gesture.gesture_id in self._gestures:
            raise ValueError(f"Gesture already registered: {gesture.gesture_id}")
        self._gestures[gesture.gesture_id] = gesture

    def get(self, gesture_id: str) -> BaseGesture:
        """Return a registered gesture by identifier."""
        return self._gestures[gesture_id]

    def all(self) -> tuple[BaseGesture, ...]:
        """Return registered gestures in registration order."""
        return tuple(self._gestures.values())
