"""Map normalized camera coordinates to a selected display and move the cursor."""

from __future__ import annotations

import math
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from air_mouse.cursor.filters import CoordinateFilter, FilterConfig, create_filter
from air_mouse.exceptions import CursorMappingError, MonitorNotFoundError

Point = tuple[int, int]


@dataclass(frozen=True, slots=True)
class MonitorInfo:
    """Display bounds in virtual-desktop coordinates.

    ``x`` and ``y`` may be negative when a monitor is positioned left of or above
    the primary display.
    """

    x: int
    y: int
    width: int
    height: int
    name: str = ""
    is_primary: bool = False

    def __post_init__(self) -> None:
        """Require usable, positive display dimensions."""
        if self.width <= 0 or self.height <= 0:
            raise ValueError("Monitor width and height must be greater than zero.")


MonitorProvider = Callable[[], Sequence[MonitorInfo]]
CursorMover = Callable[[int, int], None]
CursorPositionProvider = Callable[[], Point]


@dataclass(frozen=True, slots=True)
class CursorConfig:
    """Tuning options for camera-to-cursor movement."""

    monitor_index: int = 0
    sensitivity: float = 1.0
    dead_zone: float = 0.003
    edge_padding: float = 0.03
    acceleration: float = 2.0
    max_cursor_step_px: int = 100
    smoothing: FilterConfig = field(default_factory=FilterConfig)

    def __post_init__(self) -> None:
        """Validate cursor mapping ranges and limits."""
        if self.monitor_index < 0:
            raise ValueError("monitor_index cannot be negative.")
        if not math.isfinite(self.sensitivity) or self.sensitivity <= 0:
            raise ValueError("sensitivity must be greater than zero.")
        if not 0.0 <= self.dead_zone < 0.5:
            raise ValueError("dead_zone must be in the range [0, 0.5).")
        if not 0.0 <= self.edge_padding < 0.5:
            raise ValueError("edge_padding must be in the range [0, 0.5).")
        if not math.isfinite(self.acceleration) or self.acceleration < 0:
            raise ValueError("acceleration cannot be negative.")
        if self.max_cursor_step_px <= 0:
            raise ValueError("max_cursor_step_px must be greater than zero.")

    @classmethod
    def from_mapping(cls, values: Mapping[str, Any]) -> "CursorConfig":
        """Build cursor options from the ``cursor`` section of settings YAML."""
        smoothing_values = values.get("smoothing", {})
        if not isinstance(smoothing_values, Mapping):
            raise ValueError("cursor.smoothing must be a mapping.")
        return cls(
            monitor_index=values.get("monitor_index", 0),
            sensitivity=(
                values.get("sensitivity", 1.0)
                * values.get("mouse_speed", 1.0)
            ),
            dead_zone=values.get("dead_zone", 0.003),
            edge_padding=values.get("edge_padding", 0.03),
            acceleration=values.get("acceleration", 2.0),
            max_cursor_step_px=values.get("max_cursor_step_px", 100),
            smoothing=FilterConfig.from_mapping(smoothing_values),
        )


class CursorMapper:
    """Map normalized hand/camera positions to a monitor and move the cursor.

    ``map_coordinates`` accepts normalized camera coordinates in the 0..1 range.
    Sensitivity and acceleration scale relative movement, a dead zone ignores small
    input changes, edge padding reserves a border around the monitor, and the
    maximum step limits per-frame movement to prevent sudden jumps.

    Mapping state is maintained per instance. Create a separate mapper for an
    independent pointer stream. Call ``reset`` when hand tracking is reacquired.
    """

    def __init__(
        self,
        config: CursorConfig | None = None,
        *,
        monitor_provider: MonitorProvider | None = None,
        cursor_mover: CursorMover | None = None,
        cursor_position_provider: CursorPositionProvider | None = None,
    ) -> None:
        """Create a mapper and detect monitors without moving the pointer."""
        self.config = config or CursorConfig()
        self._monitor_provider = monitor_provider or self._detect_monitors
        self._cursor_mover = cursor_mover or self._move_os_cursor
        self._cursor_position_provider = (
            cursor_position_provider or self._get_os_cursor_position
        )
        self._monitors = tuple(self._monitor_provider())
        if not self._monitors:
            raise CursorMappingError("No monitors were detected.")
        if self.config.monitor_index >= len(self._monitors):
            raise MonitorNotFoundError(
                f"Monitor index {self.config.monitor_index} is unavailable; "
                f"detected {len(self._monitors)} monitor(s)."
            )

        self._monitor = self._monitors[self.config.monitor_index]
        self._filter: CoordinateFilter = create_filter(self.config.smoothing)
        self._last_camera: tuple[float, float] | None = None
        self._last_cursor: tuple[float, float] | None = None

    @property
    def monitors(self) -> tuple[MonitorInfo, ...]:
        """Return all detected monitor bounds in provider order."""
        return self._monitors

    @property
    def selected_monitor(self) -> MonitorInfo:
        """Return the monitor selected by ``CursorConfig.monitor_index``."""
        return self._monitor

    def validate_cursor_access(self) -> None:
        """Check OS pointer write access without changing its screen position."""
        try:
            position = self._cursor_position_provider()
            self._cursor_mover(*position)
        except Exception as error:
            if isinstance(error, CursorMappingError):
                raise
            raise CursorMappingError(
                "Unable to verify operating-system cursor access."
            ) from error

    def map_coordinates(
        self,
        camera_x: float,
        camera_y: float,
        timestamp: float | None = None,
    ) -> Point:
        """Map normalized camera coordinates to a bounded screen pixel position.

        The first input initializes the mapping at its absolute screen location.
        Later inputs move relative to the previous camera position, with configured
        sensitivity and mouse speed, acceleration, dead-zone filtering, and a
        per-frame step cap applied.

        Args:
            camera_x: Normalized horizontal camera coordinate in [0, 1].
            camera_y: Normalized vertical camera coordinate in [0, 1].
            timestamp: Optional monotonic timestamp in seconds for time-based filters.
        """
        self._validate_coordinate("camera_x", camera_x)
        self._validate_coordinate("camera_y", camera_y)
        camera_position = self._filter.apply((camera_x, camera_y), timestamp)
        camera_x = min(max(camera_position[0], 0.0), 1.0)
        camera_y = min(max(camera_position[1], 0.0), 1.0)
        camera_position = (camera_x, camera_y)
        raw_target = self._absolute_position(*camera_position)

        if self._last_camera is None or self._last_cursor is None:
            self._last_camera = camera_position
            self._last_cursor = (float(raw_target[0]), float(raw_target[1]))
            return raw_target

        delta_x = camera_x - self._last_camera[0]
        delta_y = camera_y - self._last_camera[1]
        raw_delta = math.hypot(delta_x, delta_y)

        # Adaptive dead-zone: shrinks when the hand is moving fast so fast
        # swipes are not clipped by the static threshold.
        speed_factor = min(raw_delta / max(self.config.dead_zone * 10, 1e-6), 1.0)
        effective_dead_zone = self.config.dead_zone * (1.0 - 0.75 * speed_factor)
        if raw_delta <= effective_dead_zone:
            return round(self._last_cursor[0]), round(self._last_cursor[1])

        width, height = self._usable_dimensions
        normalized_movement = min(raw_delta, 1.0)
        gain = self.config.sensitivity * (
            1.0 + self.config.acceleration * normalized_movement
        )
        move_x = delta_x * width * gain
        move_y = delta_y * height * gain
        move_x, move_y = self._limit_step(move_x, move_y)

        next_x = self._last_cursor[0] + move_x
        next_y = self._last_cursor[1] + move_y
        next_x, next_y = self._clamp_position(next_x, next_y)
        self._last_camera = camera_position
        self._last_cursor = (next_x, next_y)
        return round(next_x), round(next_y)

    def move_cursor(
        self,
        camera_x: float,
        camera_y: float,
        timestamp: float | None = None,
    ) -> Point:
        """Map a point and move the operating-system cursor to the result.

        ``timestamp`` is an optional monotonic timestamp in seconds forwarded to the
        selected time-based filter.
        """
        self._validate_coordinate("camera_x", camera_x)
        self._validate_coordinate("camera_y", camera_y)
        if self._last_camera is None or self._last_cursor is None:
            try:
                current_x, current_y = self._cursor_position_provider()
            except Exception as error:
                raise CursorMappingError(
                    "Unable to read the current operating-system cursor position."
                ) from error
            self._last_camera = (camera_x, camera_y)
            self._last_cursor = self._clamp_position(current_x, current_y)
        point = self.map_coordinates(camera_x, camera_y, timestamp)
        try:
            self._cursor_mover(*point)
        except Exception as error:
            self.reset()
            raise CursorMappingError(
                "Unable to move the operating-system cursor."
            ) from error
        return point

    def reset(self) -> None:
        """Clear tracking history so the next point starts a fresh mapping."""
        self._last_camera = None
        self._last_cursor = None
        self._filter.reset()

    @property
    def _usable_dimensions(self) -> tuple[float, float]:
        pad_x = round(self._monitor.width * self.config.edge_padding)
        pad_y = round(self._monitor.height * self.config.edge_padding)
        return (
            float(self._monitor.width - 1 - 2 * pad_x),
            float(self._monitor.height - 1 - 2 * pad_y),
        )

    def _absolute_position(self, camera_x: float, camera_y: float) -> Point:
        """Convert an absolute normalized point to the selected monitor bounds."""
        pad_x = round(self._monitor.width * self.config.edge_padding)
        pad_y = round(self._monitor.height * self.config.edge_padding)
        usable_width, usable_height = self._usable_dimensions
        normalized_x = self._scale_with_padding(camera_x)
        normalized_y = self._scale_with_padding(camera_y)
        screen_x = self._monitor.x + pad_x + normalized_x * usable_width
        screen_y = self._monitor.y + pad_y + normalized_y * usable_height
        return round(screen_x), round(screen_y)

    def _scale_with_padding(self, value: float) -> float:
        """Scale camera coordinates so the padded input range fills the display."""
        padding = self.config.edge_padding
        if padding == 0:
            return value
        return min(max((value - padding) / (1.0 - 2.0 * padding), 0.0), 1.0)

    def _limit_step(self, delta_x: float, delta_y: float) -> tuple[float, float]:
        """Cap movement magnitude while preserving its direction."""
        distance = math.hypot(delta_x, delta_y)
        maximum = float(self.config.max_cursor_step_px)
        if distance <= maximum:
            return delta_x, delta_y
        ratio = maximum / distance
        return delta_x * ratio, delta_y * ratio

    def _clamp_position(self, x: float, y: float) -> tuple[float, float]:
        """Clamp cursor position to the selected monitor's padded bounds."""
        pad_x = round(self._monitor.width * self.config.edge_padding)
        pad_y = round(self._monitor.height * self.config.edge_padding)
        min_x = self._monitor.x + pad_x
        min_y = self._monitor.y + pad_y
        max_x = self._monitor.x + self._monitor.width - 1 - pad_x
        max_y = self._monitor.y + self._monitor.height - 1 - pad_y
        return min(max(x, min_x), max_x), min(max(y, min_y), max_y)

    @staticmethod
    def _validate_coordinate(name: str, value: float) -> None:
        """Reject non-finite coordinates and values outside the normalized range."""
        if not math.isfinite(value) or not 0.0 <= value <= 1.0:
            raise ValueError(f"{name} must be a finite normalized value in [0, 1].")

    @staticmethod
    def _detect_monitors() -> Sequence[MonitorInfo]:
        """Enumerate connected monitors through the screeninfo package."""
        try:
            from screeninfo import get_monitors

            return tuple(
                MonitorInfo(
                    x=monitor.x,
                    y=monitor.y,
                    width=monitor.width,
                    height=monitor.height,
                    name=monitor.name or "",
                    is_primary=bool(getattr(monitor, "is_primary", False)),
                )
                for monitor in get_monitors()
            )
        except Exception as error:
            raise CursorMappingError("Unable to detect connected monitors.") from error

    @staticmethod
    def _move_os_cursor(x: int, y: int) -> None:
        """Move the system pointer and surface Windows input-access failures."""
        if sys.platform == "win32":
            import ctypes

            user32 = ctypes.WinDLL("user32", use_last_error=True)
            set_cursor_pos = user32.SetCursorPos
            set_cursor_pos.argtypes = (ctypes.c_int, ctypes.c_int)
            set_cursor_pos.restype = ctypes.c_int
            if not set_cursor_pos(x, y):
                error_code = ctypes.get_last_error()
                raise CursorMappingError(
                    "Windows denied cursor movement. Keep AI Gesture Mouse on "
                    "the signed-in desktop and close any secure or locked screen "
                    f"(Windows error {error_code})."
                )
            return

        try:
            import pyautogui
        except ImportError as error:
            raise CursorMappingError(
                "PyAutoGUI is required to move the cursor."
            ) from error
        pyautogui.moveTo(x, y, duration=0, _pause=False)

    @staticmethod
    def _get_os_cursor_position() -> Point:
        """Read the current system pointer position through PyAutoGUI."""
        try:
            import pyautogui
        except ImportError as error:
            raise CursorMappingError(
                "PyAutoGUI is required to read cursor position."
            ) from error
        position = pyautogui.position()
        return int(position.x), int(position.y)
