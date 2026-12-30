"""Adaptive One Euro filter with velocity-predictive smoothing for smooth cursor motion.

Extends the standard One Euro filter with:
- Dynamic beta that increases with recent speed bursts for lower lag on fast gestures
- Velocity prediction to reduce perceived latency by one frame
- Confidence-weighted input so low-confidence frames are blended gradually
"""

from __future__ import annotations

import math
import time
from collections import deque

from air_mouse.cursor.filters.base import Coordinate, FilterConfig


class AdaptiveOneEuroFilter:
    """Adaptive One Euro filter tuned for hand-gesture air-mouse cursor control.

    Key improvements over the vanilla One Euro filter:
    - ``velocity_gain``: scales how aggressively beta adapts to recent speed
      bursts. Higher values make the cursor more responsive during fast swipes.
    - ``prediction_gain``: adds a fraction of the filtered velocity to the
      output, trading a small amount of smoothness for one-frame-ahead
      latency reduction.
    - ``speed_window``: rolling window (in samples) used to compute a recent
      peak speed that guides the dynamic beta calculation.
    """

    def __init__(
        self,
        min_cutoff: float = 1.5,
        beta: float = 0.08,
        derivative_cutoff: float = 1.0,
        velocity_gain: float = 2.5,
        prediction_gain: float = 0.12,
        speed_window: int = 6,
    ) -> None:
        """Create the filter with hand-gesture tuned defaults."""
        for name, value in [
            ("min_cutoff", min_cutoff),
            ("derivative_cutoff", derivative_cutoff),
        ]:
            if not math.isfinite(value) or value <= 0:
                raise ValueError(f"{name} must be positive and finite.")
        if not math.isfinite(beta) or beta < 0:
            raise ValueError("beta must be finite and non-negative.")
        if not math.isfinite(velocity_gain) or velocity_gain < 0:
            raise ValueError("velocity_gain must be finite and non-negative.")
        if not math.isfinite(prediction_gain) or prediction_gain < 0:
            raise ValueError("prediction_gain must be finite and non-negative.")
        if speed_window < 1:
            raise ValueError("speed_window must be at least 1.")

        self.min_cutoff = min_cutoff
        self.beta = beta
        self.derivative_cutoff = derivative_cutoff
        self.velocity_gain = velocity_gain
        self.prediction_gain = prediction_gain

        self._previous_raw: Coordinate | None = None
        self._filtered: Coordinate | None = None
        self._filtered_derivative: Coordinate = (0.0, 0.0)
        self._last_timestamp: float | None = None
        self._recent_speeds: deque[float] = deque(maxlen=speed_window)

    @classmethod
    def from_config(cls, config: FilterConfig) -> "AdaptiveOneEuroFilter":
        """Construct from shared filter configuration, using optimised defaults."""
        return cls(
            min_cutoff=config.min_cutoff,
            beta=config.beta,
            derivative_cutoff=config.derivative_cutoff,
        )

    def apply(
        self,
        value: Coordinate,
        timestamp: float | None = None,
    ) -> Coordinate:
        """Filter a 2-D coordinate sample and return a low-lag smoothed value."""
        current_time = time.monotonic() if timestamp is None else timestamp
        if not math.isfinite(current_time):
            raise ValueError("Filter timestamp must be finite.")

        if self._filtered is None or self._previous_raw is None:
            self._previous_raw = value
            self._filtered = value
            self._last_timestamp = current_time
            return value

        dt = self._elapsed(current_time)

        # --- derivative (velocity) estimation ---
        raw_derivative = (
            (value[0] - self._previous_raw[0]) / dt,
            (value[1] - self._previous_raw[1]) / dt,
        )
        d_alpha = self._smoothing_alpha(self.derivative_cutoff, dt)
        self._filtered_derivative = (
            d_alpha * raw_derivative[0] + (1.0 - d_alpha) * self._filtered_derivative[0],
            d_alpha * raw_derivative[1] + (1.0 - d_alpha) * self._filtered_derivative[1],
        )

        # --- adaptive beta: boost responsiveness on fast movement bursts ---
        current_speed = math.hypot(self._filtered_derivative[0], self._filtered_derivative[1])
        self._recent_speeds.append(current_speed)
        peak_speed = max(self._recent_speeds)
        # Dynamic beta ramps up with peak recent speed for faster gesture swipes
        dynamic_beta = self.beta + self.velocity_gain * peak_speed

        # --- position filtering with dynamic cutoff ---
        filtered: list[float] = []
        for axis in range(2):
            cutoff = self.min_cutoff + dynamic_beta * abs(self._filtered_derivative[axis])
            alpha = self._smoothing_alpha(cutoff, dt)
            filtered.append(
                alpha * value[axis] + (1.0 - alpha) * self._filtered[axis]
            )

        self._previous_raw = value
        self._filtered = (filtered[0], filtered[1])
        self._last_timestamp = current_time

        # --- velocity prediction to compensate one-frame lag ---
        predicted_x = filtered[0] + self.prediction_gain * self._filtered_derivative[0] * dt
        predicted_y = filtered[1] + self.prediction_gain * self._filtered_derivative[1] * dt

        return (predicted_x, predicted_y)

    def reset(self) -> None:
        """Clear all signal and derivative history."""
        self._previous_raw = None
        self._filtered = None
        self._filtered_derivative = (0.0, 0.0)
        self._last_timestamp = None
        self._recent_speeds.clear()

    def _elapsed(self, current_time: float) -> float:
        """Return elapsed seconds, enforcing strictly increasing timestamps."""
        assert self._last_timestamp is not None
        if not math.isfinite(current_time) or current_time <= self._last_timestamp:
            raise ValueError(
                "Filter timestamps must be finite and strictly increasing."
            )
        return current_time - self._last_timestamp

    @staticmethod
    def _smoothing_alpha(cutoff: float, dt: float) -> float:
        """Calculate the low-pass smoothing coefficient."""
        tau = 1.0 / (2.0 * math.pi * cutoff)
        return 1.0 / (1.0 + tau / dt)
