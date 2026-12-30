"""Adaptive One Euro filter for low-jitter, responsive cursor coordinates."""

import math
import time

from air_mouse.cursor.filters.base import Coordinate, FilterConfig


class OneEuroFilter:
    """Filter coordinate noise while retaining responsiveness to fast movement.

    The low-pass cutoff increases with the filtered signal speed. At low speeds the
    filter suppresses small hand tremors; at high speeds it reduces lag.
    """

    def __init__(
        self,
        min_cutoff: float = 1.0,
        beta: float = 0.007,
        derivative_cutoff: float = 1.0,
    ) -> None:
        """Create the filter with standard One Euro parameters."""
        if (
            not math.isfinite(min_cutoff)
            or not math.isfinite(derivative_cutoff)
            or not math.isfinite(beta)
            or min_cutoff <= 0
            or derivative_cutoff <= 0
            or beta < 0
        ):
            raise ValueError("One Euro cutoffs must be positive and beta non-negative.")
        self.min_cutoff = min_cutoff
        self.beta = beta
        self.derivative_cutoff = derivative_cutoff
        self._previous_raw: Coordinate | None = None
        self._filtered: Coordinate | None = None
        self._filtered_derivative: Coordinate = (0.0, 0.0)
        self._last_timestamp: float | None = None

    @classmethod
    def from_config(cls, config: FilterConfig) -> "OneEuroFilter":
        """Construct this filter from shared filter configuration."""
        return cls(config.min_cutoff, config.beta, config.derivative_cutoff)

    def apply(
        self,
        value: Coordinate,
        timestamp: float | None = None,
    ) -> Coordinate:
        """Filter one coordinate sample at a monotonic timestamp in seconds."""
        current_time = time.monotonic() if timestamp is None else timestamp
        if not math.isfinite(current_time):
            raise ValueError("Filter timestamp must be finite.")
        if self._filtered is None:
            self._previous_raw = value
            self._filtered = value
            self._last_timestamp = current_time
            return value

        dt = self._elapsed(current_time)
        assert self._previous_raw is not None
        assert self._last_timestamp is not None
        derivative = tuple(
            (current - previous) / dt
            for current, previous in zip(value, self._previous_raw, strict=True)
        )
        derivative_alpha = self._smoothing_alpha(self.derivative_cutoff, dt)
        self._filtered_derivative = (
            derivative_alpha * derivative[0]
            + (1.0 - derivative_alpha) * self._filtered_derivative[0],
            derivative_alpha * derivative[1]
            + (1.0 - derivative_alpha) * self._filtered_derivative[1],
        )

        filtered: list[float] = []
        for axis in range(2):
            cutoff = self.min_cutoff + self.beta * abs(self._filtered_derivative[axis])
            alpha = self._smoothing_alpha(cutoff, dt)
            filtered.append(
                alpha * value[axis] + (1.0 - alpha) * self._filtered[axis]
            )

        self._previous_raw = value
        self._filtered = (filtered[0], filtered[1])
        self._last_timestamp = current_time
        return self._filtered

    def reset(self) -> None:
        """Clear all signal and derivative history."""
        self._previous_raw = None
        self._filtered = None
        self._filtered_derivative = (0.0, 0.0)
        self._last_timestamp = None

    def _elapsed(self, current_time: float) -> float:
        """Return positive elapsed seconds or reject a non-monotonic timestamp."""
        assert self._last_timestamp is not None
        if not math.isfinite(current_time) or current_time <= self._last_timestamp:
            raise ValueError(
                "Filter timestamps must be finite and strictly increasing."
            )
        return current_time - self._last_timestamp

    @staticmethod
    def _smoothing_alpha(cutoff: float, dt: float) -> float:
        """Calculate the low-pass coefficient for cutoff frequency and time step."""
        tau = 1.0 / (2.0 * math.pi * cutoff)
        return 1.0 / (1.0 + tau / dt)
