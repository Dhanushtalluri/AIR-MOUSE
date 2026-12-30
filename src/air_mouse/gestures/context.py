"""Immutable input context shared by detectors and gesture actions."""

from collections.abc import Mapping
from dataclasses import dataclass, field
import time
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from air_mouse.hand_tracking.models import Hand


@dataclass(frozen=True, slots=True)
class GestureContext:
    """One processing frame's data for gesture detection and execution.

    ``timestamp`` is monotonic seconds and defaults to the current monotonic time.
    ``payload`` carries application-specific values such as a camera frame, cursor
    position, or settings without coupling the engine to those subsystems.
    """

    hands: tuple["Hand", ...] = ()
    timestamp: float = field(default_factory=time.monotonic)
    payload: Mapping[str, object] = field(default_factory=dict)
