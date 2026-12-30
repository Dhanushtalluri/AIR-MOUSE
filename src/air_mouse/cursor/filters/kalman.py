"""Constant-velocity Kalman filter for 2D cursor coordinates."""

import math
import time

from air_mouse.cursor.filters.base import Coordinate, FilterConfig


class KalmanFilter:
    """Estimate cursor position and velocity with independent 1D Kalman axes.

    Each axis uses position and velocity state with a constant-velocity transition.
    ``process_noise`` controls how readily the model adapts to acceleration;
    ``measurement_noise`` controls trust in each incoming coordinate.
    """

    def __init__(
        self,
        process_noise: float = 1e-3,
        measurement_noise: float = 1e-2,
    ) -> None:
        """Create the filter with valid process and measurement noise."""
        if not math.isfinite(process_noise) or process_noise < 0:
            raise ValueError("process_noise must be finite and non-negative.")
        if not math.isfinite(measurement_noise) or measurement_noise <= 0:
            raise ValueError("measurement_noise must be finite and greater than zero.")
        self.process_noise = process_noise
        self.measurement_noise = measurement_noise
        self._state: list[list[float]] | None = None
        self._covariance: list[list[list[float]]] | None = None
        self._last_timestamp: float | None = None

    @classmethod
    def from_config(cls, config: FilterConfig) -> "KalmanFilter":
        """Construct this filter from shared filter configuration."""
        return cls(config.process_noise, config.measurement_noise)

    def apply(
        self,
        value: Coordinate,
        timestamp: float | None = None,
    ) -> Coordinate:
        """Update the estimate with one coordinate measurement."""
        current_time = time.monotonic() if timestamp is None else timestamp
        if not math.isfinite(current_time):
            raise ValueError("Filter timestamp must be finite.")
        if self._state is None:
            self._state = [[value[0], 0.0], [value[1], 0.0]]
            self._covariance = [
                [[1.0, 0.0], [0.0, 1.0]],
                [[1.0, 0.0], [0.0, 1.0]],
            ]
            self._last_timestamp = current_time
            return value

        assert self._covariance is not None
        assert self._last_timestamp is not None
        dt = current_time - self._last_timestamp
        if dt <= 0:
            raise ValueError("Filter timestamps must be strictly increasing.")

        estimates = [
            self._update_axis(axis, value[axis], dt)
            for axis in range(2)
        ]
        self._last_timestamp = current_time
        return estimates[0], estimates[1]

    def reset(self) -> None:
        """Clear position, velocity, covariance, and timestamp history."""
        self._state = None
        self._covariance = None
        self._last_timestamp = None

    def _update_axis(self, axis: int, measurement: float, dt: float) -> float:
        """Predict and update one scalar position/velocity state."""
        assert self._state is not None
        assert self._covariance is not None
        position, velocity = self._state[axis]
        p00, p01 = self._covariance[axis][0]
        p10, p11 = self._covariance[axis][1]

        predicted_position = position + dt * velocity
        predicted_velocity = velocity
        dt2 = dt * dt
        dt3 = dt2 * dt
        dt4 = dt2 * dt2
        q = self.process_noise
        predicted_p00 = p00 + dt * (p01 + p10) + dt2 * p11 + q * dt4 / 4.0
        predicted_p01 = p01 + dt * p11 + q * dt3 / 2.0
        predicted_p10 = p10 + dt * p11 + q * dt3 / 2.0
        predicted_p11 = p11 + q * dt2

        innovation = measurement - predicted_position
        innovation_covariance = predicted_p00 + self.measurement_noise
        gain_position = predicted_p00 / innovation_covariance
        gain_velocity = predicted_p10 / innovation_covariance
        updated_position = predicted_position + gain_position * innovation
        updated_velocity = predicted_velocity + gain_velocity * innovation

        updated_p00 = (1.0 - gain_position) * predicted_p00
        updated_p01 = (1.0 - gain_position) * predicted_p01
        updated_p10 = predicted_p10 - gain_velocity * predicted_p00
        updated_p11 = predicted_p11 - gain_velocity * predicted_p01
        symmetric_off_diagonal = (updated_p01 + updated_p10) / 2.0

        self._state[axis] = [updated_position, updated_velocity]
        self._covariance[axis] = [
            [updated_p00, symmetric_off_diagonal],
            [symmetric_off_diagonal, updated_p11],
        ]
        return updated_position
