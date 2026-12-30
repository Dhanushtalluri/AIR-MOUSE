"""Extensible object-oriented gesture detection and dispatch architecture."""

from air_mouse.gestures.actions import ActionResult, CallbackAction, GestureAction
from air_mouse.gestures.base import BaseGesture, GestureDetector, PredicateDetector
from air_mouse.gestures.config import GestureEngineConfig, GesturePolicy
from air_mouse.gestures.context import GestureContext
from air_mouse.gestures.engine import GestureEngine, GestureEvent
from air_mouse.gestures.factory import GestureFactory, build_gesture_registry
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

__all__ = [
    "ActionResult",
    "ApplicationGesture",
    "BaseGesture",
    "BrightnessGesture",
    "CallbackAction",
    "ClickGesture",
    "DoubleClickGesture",
    "DragGesture",
    "GestureAction",
    "GestureContext",
    "GestureDetector",
    "GestureEngine",
    "GestureEngineConfig",
    "GestureEvent",
    "GestureFactory",
    "GesturePolicy",
    "GestureRegistry",
    "MoveGesture",
    "PredicateDetector",
    "RightClickGesture",
    "ScreenshotGesture",
    "ScrollGesture",
    "VolumeGesture",
    "ZoomGesture",
    "build_gesture_registry",
]
