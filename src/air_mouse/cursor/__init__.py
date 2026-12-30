"""Cursor coordinate mapping and operating-system cursor control."""

from air_mouse.cursor.mapper import CursorConfig, CursorMapper, MonitorInfo
from air_mouse.cursor.filters import (
    CoordinateFilter,
    ExponentialMovingAverageFilter,
    FilterConfig,
    KalmanFilter,
    MovingAverageFilter,
    OneEuroFilter,
)

__all__ = [
    "CoordinateFilter",
    "CursorConfig",
    "CursorMapper",
    "ExponentialMovingAverageFilter",
    "FilterConfig",
    "KalmanFilter",
    "MonitorInfo",
    "MovingAverageFilter",
    "OneEuroFilter",
]
