"""Exponential moving average filter for 2D cursor coordinates."""

from air_mouse.cursor.filters.base import Coordinate, FilterConfig


class ExponentialMovingAverageFilter:
    """Smooth coordinates using a constant exponential weighting factor."""

    def __init__(self, alpha: float = 0.4) -> None:
        """Create the filter; higher ``alpha`` follows input more closely."""
        if not 0.0 < alpha <= 1.0:
            raise ValueError("alpha must be in the range (0, 1].")
        self.alpha = alpha
        self._value: Coordinate | None = None

    @classmethod
    def from_config(cls, config: FilterConfig) -> "ExponentialMovingAverageFilter":
        """Construct this filter from shared filter configuration."""
        return cls(alpha=config.alpha)

    def apply(
        self,
        value: Coordinate,
        timestamp: float | None = None,
    ) -> Coordinate:
        """Blend the latest coordinate with the previous filtered coordinate."""
        del timestamp
        if self._value is None:
            self._value = value
        else:
            self._value = (
                self.alpha * value[0] + (1.0 - self.alpha) * self._value[0],
                self.alpha * value[1] + (1.0 - self.alpha) * self._value[1],
            )
        return self._value

    def reset(self) -> None:
        """Forget the previous filtered coordinate."""
        self._value = None
