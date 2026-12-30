"""Unit tests for independent cursor coordinate filters and configuration."""

import unittest

from air_mouse.cursor import (
    CursorConfig,
    CursorMapper,
    ExponentialMovingAverageFilter,
    FilterConfig,
    KalmanFilter,
    MonitorInfo,
    MovingAverageFilter,
    OneEuroFilter,
)
from air_mouse.cursor.filters import create_filter
from air_mouse.cursor.filters.base import NoOpFilter


class CoordinateFilterTests(unittest.TestCase):
    """Verify filter behavior, reset semantics, and mapper integration."""

    def test_moving_average_uses_recent_window(self) -> None:
        """Moving average returns the mean of its rolling window."""
        filter_instance = MovingAverageFilter(window_size=2)

        self.assertEqual(filter_instance.apply((0.0, 2.0)), (0.0, 2.0))
        self.assertEqual(filter_instance.apply((1.0, 4.0)), (0.5, 3.0))
        self.assertEqual(filter_instance.apply((1.0, 6.0)), (1.0, 5.0))

    def test_exponential_moving_average_uses_alpha(self) -> None:
        """EMA blends each measurement with its previous estimate."""
        filter_instance = ExponentialMovingAverageFilter(alpha=0.5)

        self.assertEqual(filter_instance.apply((0.0, 0.0)), (0.0, 0.0))
        self.assertEqual(filter_instance.apply((1.0, 2.0)), (0.5, 1.0))

    def test_one_euro_filter_smooths_and_requires_increasing_time(self) -> None:
        """One Euro returns a filtered value and rejects duplicate timestamps."""
        filter_instance = OneEuroFilter(min_cutoff=1.0, beta=0.0)

        self.assertEqual(filter_instance.apply((0.0, 0.0), timestamp=1.0), (0.0, 0.0))
        smoothed = filter_instance.apply((1.0, 1.0), timestamp=2.0)
        self.assertGreater(smoothed[0], 0.0)
        self.assertLess(smoothed[0], 1.0)
        with self.assertRaises(ValueError):
            filter_instance.apply((2.0, 2.0), timestamp=2.0)

    def test_kalman_filter_smooths_measurement(self) -> None:
        """Kalman estimate moves toward a new measurement without jumping to it."""
        filter_instance = KalmanFilter(process_noise=0.0, measurement_noise=0.1)

        self.assertEqual(filter_instance.apply((0.0, 0.0), timestamp=1.0), (0.0, 0.0))
        estimate = filter_instance.apply((1.0, 1.0), timestamp=2.0)
        self.assertGreater(estimate[0], 0.0)
        self.assertLess(estimate[0], 1.0)

    def test_all_filters_reset_to_first_sample(self) -> None:
        """Reset clears state for every stateful filter implementation."""
        filters = (
            MovingAverageFilter(3),
            ExponentialMovingAverageFilter(),
            OneEuroFilter(),
            KalmanFilter(),
        )
        for filter_instance in filters:
            with self.subTest(filter_type=type(filter_instance).__name__):
                filter_instance.apply((0.0, 0.0), timestamp=1.0)
                filter_instance.apply((1.0, 1.0), timestamp=2.0)
                filter_instance.reset()
                self.assertEqual(
                    filter_instance.apply((0.25, 0.75), timestamp=1.0),
                    (0.25, 0.75),
                )

    def test_filter_factory_switches_by_configuration(self) -> None:
        """Each supported configuration name creates the matching implementation."""
        expected_types = {
            "none": type(create_filter(FilterConfig(name="none"))),
            "moving_average": MovingAverageFilter,
            "ema": ExponentialMovingAverageFilter,
            "one_euro": OneEuroFilter,
            "kalman": KalmanFilter,
        }
        for name, expected_type in expected_types.items():
            with self.subTest(name=name):
                self.assertIsInstance(
                    create_filter(FilterConfig(name=name)),
                    expected_type,
                )

    def test_no_op_filter_and_invalid_filter_configs(self) -> None:
        """Pass-through filtering and configuration range checks are stable."""
        no_op = NoOpFilter()
        point = (0.2, 0.8)
        self.assertEqual(no_op.apply(point, timestamp=1.0), point)
        no_op.reset()
        for kwargs in (
            {"window_size": 0},
            {"alpha": 0},
            {"min_cutoff": 0},
            {"beta": -0.1},
            {"derivative_cutoff": 0},
            {"process_noise": -1},
            {"measurement_noise": 0},
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                FilterConfig(**kwargs)

    def test_time_filters_reject_non_finite_or_non_increasing_timestamps(self) -> None:
        """Time-aware filters reject timestamp values that break their models."""
        for filter_instance in (OneEuroFilter(), KalmanFilter()):
            with self.subTest(filter_type=type(filter_instance).__name__):
                with self.assertRaises(ValueError):
                    filter_instance.apply((0.0, 0.0), timestamp=float("nan"))
                filter_instance.apply((0.0, 0.0), timestamp=1.0)
                with self.assertRaises(ValueError):
                    filter_instance.apply((1.0, 1.0), timestamp=1.0)

    def test_filter_constructors_reject_invalid_parameters(self) -> None:
        with self.assertRaises(ValueError):
            MovingAverageFilter(0)
        with self.assertRaises(ValueError):
            ExponentialMovingAverageFilter(0)
        with self.assertRaises(ValueError):
            OneEuroFilter(min_cutoff=float("inf"))
        with self.assertRaises(ValueError):
            KalmanFilter(measurement_noise=-1)

    def test_cursor_settings_mapping_selects_smoothing_filter(self) -> None:
        """YAML-style cursor settings select the configured filter in the mapper."""
        monitor = MonitorInfo(0, 0, 1000, 800)
        config = CursorConfig.from_mapping(
            {
                "edge_padding": 0,
                "acceleration": 0,
                "smoothing": {"name": "moving_average", "window_size": 2},
            }
        )
        mapper = CursorMapper(config, monitor_provider=lambda: [monitor])

        self.assertEqual(mapper.map_coordinates(0.5, 0.5), (500, 400))
        self.assertEqual(mapper.map_coordinates(0.7, 0.5), (600, 400))


if __name__ == "__main__":
    unittest.main()
