"""Finite-window moving average for 2D cursor coordinates."""

from collections import deque

from air_mouse.cursor.filters.base import Coordinate, FilterConfig


class MovingAverageFilter:
    """Smooth coordinates by averaging the most recent fixed-size sample window."""

    def __init__(self, window_size: int = 5) -> None:
        """Create a moving average filter with ``window_size`` samples."""
        if window_size <= 0:
            raise ValueError("window_size must be greater than zero.")
        self.window_size = window_size
        self._samples: deque[Coordinate] = deque(maxlen=window_size)

    @classmethod
    def from_config(cls, config: FilterConfig) -> "MovingAverageFilter":
        """Construct this filter from shared filter configuration."""
        return cls(window_size=config.window_size)

    def apply(
        self,
        value: Coordinate,
        timestamp: float | None = None,
    ) -> Coordinate:
        """Add one coordinate and return the arithmetic mean of the window."""
        del timestamp
        self._samples.append(value)
        count = len(self._samples)
        return (
            sum(sample[0] for sample in self._samples) / count,
            sum(sample[1] for sample in self._samples) / count,
        )

    def reset(self) -> None:
        """Discard buffered samples."""
        self._samples.clear()
