"""Concrete gesture type declarations and scheduling defaults."""

from air_mouse.gestures.types.application import ApplicationGesture
from air_mouse.gestures.types.brightness import BrightnessGesture
from air_mouse.gestures.types.click import ClickGesture
from air_mouse.gestures.types.double_click import DoubleClickGesture
from air_mouse.gestures.types.drag import DragGesture
from air_mouse.gestures.types.move import MoveGesture
from air_mouse.gestures.types.right_click import RightClickGesture
from air_mouse.gestures.types.screenshot import ScreenshotGesture
from air_mouse.gestures.types.scroll import ScrollGesture
from air_mouse.gestures.types.volume import VolumeGesture
from air_mouse.gestures.types.zoom import ZoomGesture

__all__ = [
    "ApplicationGesture",
    "BrightnessGesture",
    "ClickGesture",
    "DoubleClickGesture",
    "DragGesture",
    "MoveGesture",
    "RightClickGesture",
    "ScreenshotGesture",
    "ScrollGesture",
    "VolumeGesture",
    "ZoomGesture",
]
