"""Gesture arbitration, cooldown management, and action dispatch."""

import math
from dataclasses import dataclass

from air_mouse.gestures.actions import ActionResult
from air_mouse.gestures.base import BaseGesture
from air_mouse.gestures.config import GestureEngineConfig
from air_mouse.gestures.context import GestureContext
from air_mouse.gestures.registry import GestureRegistry


@dataclass(frozen=True, slots=True)
class GestureEvent:
    """One gesture action selected and processed by the engine."""

    gesture_id: str
    confidence: float
    priority: int
    timestamp: float
    result: ActionResult


class GestureEngine:
    """Evaluate registered gestures and execute the highest-priority matches.

    Each gesture owns its detection and action strategies. The engine handles only
    shared scheduling concerns: thresholds are evaluated by gestures, cooldowns by
    identifier, and ties by confidence. At most ``max_actions_per_frame`` are run.
    """

    def __init__(
        self,
        registry: GestureRegistry,
        *,
        max_actions_per_frame: int = 1,
    ) -> None:
        """Create an engine over a registry of configured gesture instances."""
        if max_actions_per_frame <= 0:
            raise ValueError("max_actions_per_frame must be greater than zero.")
        self.registry = registry
        self.max_actions_per_frame = max_actions_per_frame
        self._last_execution: dict[str, float] = {}

    @classmethod
    def from_config(
        cls,
        registry: GestureRegistry,
        config: GestureEngineConfig,
    ) -> "GestureEngine":
        """Construct an engine using the configured per-frame dispatch limit."""
        return cls(
            registry,
            max_actions_per_frame=config.max_actions_per_frame,
        )

    def process(self, context: GestureContext) -> tuple[GestureEvent, ...]:
        """Evaluate a context and execute eligible matches by priority order."""
        if not math.isfinite(context.timestamp):
            raise ValueError("GestureContext timestamp must be finite.")

        candidates: list[BaseGesture] = []
        for gesture in self.registry.all():
            last_execution = self._last_execution.get(gesture.gesture_id)
            if (
                last_execution is not None
                and context.timestamp - last_execution < gesture.cooldown()
            ):
                continue
            if gesture.detect(context):
                candidates.append(gesture)

        candidates.sort(
            key=lambda gesture: (gesture.priority(), gesture.confidence()),
            reverse=True,
        )
        events: list[GestureEvent] = []
        for gesture in candidates[: self.max_actions_per_frame]:
            result = gesture.execute(context)
            if result.success:
                self._last_execution[gesture.gesture_id] = context.timestamp
            events.append(
                GestureEvent(
                    gesture_id=gesture.gesture_id,
                    confidence=gesture.confidence(),
                    priority=gesture.priority(),
                    timestamp=context.timestamp,
                    result=result,
                )
            )
        return tuple(events)
