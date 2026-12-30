"""Action contracts and callback adapter for gesture execution."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Protocol

from air_mouse.gestures.context import GestureContext


@dataclass(frozen=True, slots=True)
class ActionResult:
    """Outcome returned by a gesture action handler."""

    success: bool
    message: str = ""
    data: Mapping[str, object] = field(default_factory=dict)


class GestureAction(Protocol):
    """Interface for an action bound to a gesture."""

    def execute(self, context: GestureContext) -> ActionResult:
        """Perform the associated application action."""
        ...


class CallbackAction:
    """Adapt a callable into a ``GestureAction`` implementation."""

    def __init__(self, callback: Callable[[GestureContext], ActionResult]) -> None:
        """Create an action backed by ``callback``."""
        self._callback = callback

    def execute(self, context: GestureContext) -> ActionResult:
        """Invoke the configured callback."""
        return self._callback(context)
