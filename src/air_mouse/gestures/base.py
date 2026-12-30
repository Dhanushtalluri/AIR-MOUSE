"""Common gesture contract and injectable confidence-based detector."""

import math
from collections.abc import Callable
from typing import ClassVar, Protocol

from air_mouse.exceptions import GestureDetectionError, GestureExecutionError
from air_mouse.gestures.actions import ActionResult, GestureAction
from air_mouse.gestures.context import GestureContext


class GestureDetector(Protocol):
    """A detector returns a confidence score between zero and one."""

    def detect(self, context: GestureContext) -> float:
        """Return this gesture's confidence for the provided context."""
        ...


class PredicateDetector:
    """Adapt a confidence-producing function into a gesture detector."""

    def __init__(self, predicate: Callable[[GestureContext], float]) -> None:
        """Create a detector backed by ``predicate``."""
        self._predicate = predicate

    def detect(self, context: GestureContext) -> float:
        """Evaluate and return the predicate's confidence score."""
        return self._predicate(context)


class BaseGesture:
    """Base implementation of the lifecycle shared by all gesture types.

    Concrete gesture classes define their stable identifier and default scheduling
    values. Gesture-specific landmark rules and actions are injected as strategies,
    so this engine does not make assumptions about gesture thresholds or side effects.
    """

    gesture_id: ClassVar[str] = "base"
    default_cooldown_seconds: ClassVar[float] = 0.0
    default_priority: ClassVar[int] = 0

    def __init__(
        self,
        detector: GestureDetector,
        action: GestureAction,
        *,
        confidence_threshold: float = 0.75,
        cooldown_seconds: float | None = None,
        priority: int | None = None,
    ) -> None:
        """Bind a detector and action, with optional policy overrides."""
        if (
            not math.isfinite(confidence_threshold)
            or not 0.0 <= confidence_threshold <= 1.0
        ):
            raise ValueError("confidence_threshold must be in the range [0, 1].")
        effective_cooldown = (
            self.default_cooldown_seconds
            if cooldown_seconds is None
            else cooldown_seconds
        )
        if not math.isfinite(effective_cooldown) or effective_cooldown < 0:
            raise ValueError("cooldown_seconds must be finite and non-negative.")

        self._detector = detector
        self._action = action
        self._confidence_threshold = confidence_threshold
        self._cooldown_seconds = effective_cooldown
        self._priority = self.default_priority if priority is None else priority
        self._confidence = 0.0
        self._detected = False

    def detect(self, context: GestureContext) -> bool:
        """Evaluate this gesture and retain its latest confidence score."""
        try:
            score = float(self._detector.detect(context))
        except Exception as error:
            self._confidence = 0.0
            self._detected = False
            raise GestureDetectionError(
                f"Detector for '{self.gesture_id}' failed."
            ) from error
        if not math.isfinite(score) or not 0.0 <= score <= 1.0:
            self._confidence = 0.0
            self._detected = False
            raise GestureDetectionError(
                f"Detector for '{self.gesture_id}' returned an invalid confidence."
            )
        self._confidence = score
        self._detected = score >= self._confidence_threshold
        return self._detected

    def execute(self, context: GestureContext) -> ActionResult:
        """Execute the configured action only after a successful detection."""
        if not self._detected:
            raise GestureExecutionError(
                f"Gesture '{self.gesture_id}' cannot execute before detection."
            )
        try:
            return self._action.execute(context)
        except Exception as error:
            raise GestureExecutionError(
                f"Action for '{self.gesture_id}' failed."
            ) from error

    def confidence(self) -> float:
        """Return the latest detector score in [0, 1]."""
        return self._confidence

    def cooldown(self) -> float:
        """Return the minimum seconds between successful executions."""
        return self._cooldown_seconds

    def priority(self) -> int:
        """Return the arbitration priority; higher values run first."""
        return self._priority
