"""Shared filter interface and configuration for 2D coordinates."""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Literal, Protocol

Coordinate = tuple[float, float]
FilterName = Literal["none", "moving_average", "ema", "one_euro", "adaptive_one_euro", "kalman"]


class CoordinateFilter(Protocol):
    """Interface implemented by all cursor coordinate filters."""

    def apply(
        self,
        value: Coordinate,
        timestamp: float | None = None,
    ) -> Coordinate:
        """Return a filtered coordinate, optionally using seconds timestamp."""
        ...

    def reset(self) -> None:
        """Clear internal state so the next sample starts a new sequence."""
        ...


@dataclass(frozen=True, slots=True)
class FilterConfig:
    """Settings for selecting and tuning a cursor coordinate filter.

    ``name`` may be ``none``, ``moving_average``, ``ema``, ``one_euro``, or
    ``kalman``. Tuning fields are shared here so the same settings object can be
    created directly or loaded from a YAML mapping.
    """

    name: FilterName = "one_euro"
    window_size: int = 5
    alpha: float = 0.4
    min_cutoff: float = 1.0
    beta: float = 0.007
    derivative_cutoff: float = 1.0
    process_noise: float = 1e-3
    measurement_noise: float = 1e-2

    def __post_init__(self) -> None:
        """Validate settings for each supported filter implementation."""
        if self.name not in ("none", "moving_average", "ema", "one_euro", "adaptive_one_euro", "kalman"):
            raise ValueError(f"Unsupported cursor filter: {self.name}")
        if self.window_size <= 0:
            raise ValueError("window_size must be greater than zero.")
        if not math.isfinite(self.alpha) or not 0.0 < self.alpha <= 1.0:
            raise ValueError("alpha must be finite and in the range (0, 1].")
        if not math.isfinite(self.min_cutoff) or self.min_cutoff <= 0:
            raise ValueError("min_cutoff must be finite and greater than zero.")
        if not math.isfinite(self.beta) or self.beta < 0:
            raise ValueError("beta must be finite and non-negative.")
        if not math.isfinite(self.derivative_cutoff) or self.derivative_cutoff <= 0:
            raise ValueError("derivative_cutoff must be finite and greater than zero.")
        if not math.isfinite(self.process_noise) or self.process_noise < 0:
            raise ValueError("process_noise must be finite and non-negative.")
        if not math.isfinite(self.measurement_noise) or self.measurement_noise <= 0:
            raise ValueError("measurement_noise must be finite and greater than zero.")

    @classmethod
    def from_mapping(cls, values: Mapping[str, Any]) -> "FilterConfig":
        """Create filter settings from a YAML ``cursor.smoothing`` mapping."""
        return cls(
            name=values.get("name", "none"),
            window_size=values.get("window_size", 5),
            alpha=values.get("alpha", 0.4),
            min_cutoff=values.get("min_cutoff", 1.0),
            beta=values.get("beta", 0.007),
            derivative_cutoff=values.get("derivative_cutoff", 1.0),
            process_noise=values.get("process_noise", 1e-3),
            measurement_noise=values.get("measurement_noise", 1e-2),
        )


class NoOpFilter:
    """Pass coordinates through unchanged; useful for disabling smoothing."""

    def apply(
        self,
        value: Coordinate,
        timestamp: float | None = None,
    ) -> Coordinate:
        """Return the input unchanged."""
        del timestamp
        return value

    def reset(self) -> None:
        """Do nothing because the pass-through filter holds no state."""

