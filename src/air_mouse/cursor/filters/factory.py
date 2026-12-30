"""Construct a coordinate filter from its typed configuration."""

from air_mouse.cursor.filters.adaptive_one_euro import AdaptiveOneEuroFilter
from air_mouse.cursor.filters.base import CoordinateFilter, FilterConfig, NoOpFilter
from air_mouse.cursor.filters.ema import ExponentialMovingAverageFilter
from air_mouse.cursor.filters.kalman import KalmanFilter
from air_mouse.cursor.filters.moving_average import MovingAverageFilter
from air_mouse.cursor.filters.one_euro import OneEuroFilter


def create_filter(config: FilterConfig) -> CoordinateFilter:
    """Build the configured cursor filter using the shared interface."""
    if config.name == "none":
        return NoOpFilter()
    if config.name == "moving_average":
        return MovingAverageFilter.from_config(config)
    if config.name == "ema":
        return ExponentialMovingAverageFilter.from_config(config)
    if config.name == "one_euro":
        return OneEuroFilter.from_config(config)
    if config.name == "adaptive_one_euro":
        return AdaptiveOneEuroFilter.from_config(config)
    if config.name == "kalman":
        return KalmanFilter.from_config(config)
    raise ValueError(f"Unsupported cursor filter: {config.name}")
