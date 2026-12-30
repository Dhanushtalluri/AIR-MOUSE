"""Composable coordinate filters for smoothing camera-driven cursor input."""

from air_mouse.cursor.filters.adaptive_one_euro import AdaptiveOneEuroFilter
from air_mouse.cursor.filters.base import (
    Coordinate,
    CoordinateFilter,
    FilterConfig,
    FilterName,
    NoOpFilter,
)
from air_mouse.cursor.filters.ema import ExponentialMovingAverageFilter
from air_mouse.cursor.filters.factory import create_filter
from air_mouse.cursor.filters.kalman import KalmanFilter
from air_mouse.cursor.filters.moving_average import MovingAverageFilter
from air_mouse.cursor.filters.one_euro import OneEuroFilter

__all__ = [
    "AdaptiveOneEuroFilter",
    "Coordinate",
    "CoordinateFilter",
    "ExponentialMovingAverageFilter",
    "FilterConfig",
    "FilterName",
    "KalmanFilter",
    "MovingAverageFilter",
    "NoOpFilter",
    "OneEuroFilter",
    "create_filter",
]
