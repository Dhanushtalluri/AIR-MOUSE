"""Shared input-control value types."""

from enum import Enum


class MouseButton(str, Enum):
    """Portable names for supported mouse buttons."""

    LEFT = "left"
    RIGHT = "right"
    MIDDLE = "middle"
