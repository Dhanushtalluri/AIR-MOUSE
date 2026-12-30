"""Gesture class lookup and dependency wiring helpers."""

from collections.abc import Mapping

from air_mouse.gestures.actions import GestureAction
from air_mouse.gestures.base import BaseGesture, GestureDetector
from air_mouse.gestures.config import GestureEngineConfig, GesturePolicy
from air_mouse.gestures.registry import GestureRegistry
from air_mouse.gestures.types import (
    ApplicationGesture,
    BrightnessGesture,
    ClickGesture,
    DoubleClickGesture,
    DragGesture,
    MoveGesture,
    RightClickGesture,
    ScreenshotGesture,
    ScrollGesture,
    VolumeGesture,
    ZoomGesture,
)

GESTURE_TYPES: Mapping[str, type[BaseGesture]] = {
    gesture_type.gesture_id: gesture_type
    for gesture_type in (
        MoveGesture,
        ClickGesture,
        RightClickGesture,
        DoubleClickGesture,
        DragGesture,
        ScrollGesture,
        ZoomGesture,
        ScreenshotGesture,
        VolumeGesture,
        BrightnessGesture,
        ApplicationGesture,
    )
}


class GestureFactory:
    """Construct a gesture class using configured detector and action strategies."""

    @staticmethod
    def create(
        gesture_id: str,
        detector: GestureDetector,
        action: GestureAction,
        policy: GesturePolicy | None = None,
    ) -> BaseGesture:
        """Create one registered gesture type without branching by gesture kind."""
        try:
            gesture_type = GESTURE_TYPES[gesture_id]
        except KeyError as error:
            raise ValueError(f"Unknown gesture type: {gesture_id}") from error

        effective_policy = policy or GesturePolicy()
        return gesture_type(
            detector,
            action,
            confidence_threshold=effective_policy.confidence_threshold,
            cooldown_seconds=effective_policy.cooldown_seconds,
            priority=effective_policy.priority,
        )


def build_gesture_registry(
    detectors: Mapping[str, GestureDetector],
    actions: Mapping[str, GestureAction],
    config: GestureEngineConfig | None = None,
) -> GestureRegistry:
    """Wire available detector/action pairs into a gesture registry.

    Gesture identifiers are resolved through ``GESTURE_TYPES``. A gesture is added
    only when both strategies are supplied, so applications can enable a subset.
    """
    engine_config = config or GestureEngineConfig()
    gestures: list[BaseGesture] = []
    for gesture_id in GESTURE_TYPES:
        detector = detectors.get(gesture_id)
        action = actions.get(gesture_id)
        if detector is None or action is None:
            continue
        gestures.append(
            GestureFactory.create(
                gesture_id,
                detector,
                action,
                engine_config.policies.get(gesture_id),
            )
        )
    return GestureRegistry(gestures)
