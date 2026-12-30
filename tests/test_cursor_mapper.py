"""Unit tests for normalized camera-to-screen cursor mapping."""

import math
import sys
import unittest
from dataclasses import replace
from types import ModuleType, SimpleNamespace
from typing import Any

import pytest

from air_mouse.cursor import CursorConfig, CursorMapper, FilterConfig, MonitorInfo
from air_mouse.exceptions import CursorMappingError, MonitorNotFoundError


class CursorMapperTests(unittest.TestCase):
    """Exercise cursor mapping without accessing the host desktop."""

    def setUp(self) -> None:
        """Provide a predictable display for mapping tests."""
        self.monitor = MonitorInfo(
            x=0,
            y=0,
            width=1000,
            height=800,
            name="test",
            is_primary=True,
        )

    def build_mapper(
        self,
        config: CursorConfig | None = None,
        **kwargs: Any,
    ) -> CursorMapper:
        """Create a mapper with monitor detection isolated from the host desktop."""
        base_config = config or CursorConfig()
        deterministic_config = replace(
            base_config,
            smoothing=FilterConfig(name="none"),
        )
        return CursorMapper(
            deterministic_config,
            monitor_provider=lambda: [self.monitor],
            **kwargs,
        )

    def test_maps_camera_edges_to_padded_monitor_edges(self) -> None:
        """Normalized input endpoints map inside the configured edge padding."""
        mapper = self.build_mapper(CursorConfig(edge_padding=0.1))

        self.assertEqual(mapper.map_coordinates(0.0, 0.0), (100, 80))
        mapper.reset()
        self.assertEqual(mapper.map_coordinates(1.0, 1.0), (899, 719))

    def test_detects_and_selects_multiple_monitors(self) -> None:
        """The configured index selects a monitor with negative virtual coordinates."""
        displays = [
            MonitorInfo(0, 0, 1920, 1080, "main", True),
            MonitorInfo(-1280, 0, 1280, 1024, "left"),
        ]
        mapper = CursorMapper(
            CursorConfig(monitor_index=1, edge_padding=0),
            monitor_provider=lambda: displays,
        )

        self.assertEqual(len(mapper.monitors), 2)
        self.assertEqual(mapper.selected_monitor.name, "left")
        self.assertEqual(mapper.map_coordinates(0.5, 0.5), (-640, 512))

    def test_unknown_monitor_index_raises(self) -> None:
        """An out-of-range monitor selection fails with a specific error."""
        with self.assertRaises(MonitorNotFoundError):
            self.build_mapper(CursorConfig(monitor_index=1))

    def test_dead_zone_suppresses_small_camera_motion(self) -> None:
        """Small normalized movement leaves the mapped cursor position unchanged."""
        mapper = self.build_mapper(
            CursorConfig(edge_padding=0, dead_zone=0.01, acceleration=0),
        )
        initial = mapper.map_coordinates(0.5, 0.5)

        self.assertEqual(mapper.map_coordinates(0.505, 0.5), initial)

    def test_sensitivity_scales_relative_movement(self) -> None:
        """Higher sensitivity produces proportionally more movement."""
        slow = self.build_mapper(
            CursorConfig(edge_padding=0, sensitivity=1, acceleration=0),
        )
        fast = self.build_mapper(
            CursorConfig(edge_padding=0, sensitivity=2, acceleration=0),
        )
        slow.map_coordinates(0.5, 0.5)
        fast.map_coordinates(0.5, 0.5)

        slow_delta = slow.map_coordinates(0.55, 0.5)[0] - 500
        fast_delta = fast.map_coordinates(0.55, 0.5)[0] - 500
        self.assertEqual(fast_delta, 2 * slow_delta)

    def test_acceleration_increases_gain_for_larger_motion(self) -> None:
        """Acceleration amplifies a larger camera displacement."""
        mapper = self.build_mapper(
            CursorConfig(edge_padding=0, acceleration=2, max_cursor_step_px=1000),
        )
        start = mapper.map_coordinates(0.5, 0.5)
        end = mapper.map_coordinates(0.6, 0.5)

        expected = 0.1 * (self.monitor.width - 1) * (1 + 2 * 0.1)
        self.assertTrue(math.isclose(end[0] - start[0], expected, abs_tol=1))

    def test_maximum_step_prevents_cursor_jumps(self) -> None:
        """A large tracked-coordinate change is capped to the configured step."""
        mapper = self.build_mapper(
            CursorConfig(edge_padding=0, dead_zone=0, max_cursor_step_px=30),
        )
        previous = mapper.map_coordinates(0.1, 0.1)
        current = mapper.map_coordinates(0.9, 0.9)

        self.assertLessEqual(math.dist(previous, current), 30.0)

    def test_move_cursor_anchors_to_pointer_and_uses_injected_mover(self) -> None:
        """The first move preserves the pointer; later motion uses the mover."""
        calls: list[tuple[int, int]] = []
        mapper = self.build_mapper(
            CursorConfig(edge_padding=0, dead_zone=0, acceleration=0),
            cursor_mover=lambda x, y: calls.append((x, y)),
            cursor_position_provider=lambda: (400, 300),
        )

        self.assertEqual(mapper.move_cursor(0.5, 0.5), (400, 300))
        self.assertEqual(mapper.move_cursor(0.6, 0.5), (500, 300))
        self.assertEqual(calls, [(400, 300), (500, 300)])

    def test_rejects_invalid_normalized_coordinates(self) -> None:
        """Coordinates must be finite and inside the normalized range."""
        mapper = self.build_mapper()
        invalid_points = (
            (-0.1, 0.5),
            (0.5, 1.1),
            (math.nan, 0.5),
            (math.inf, 0.5),
        )
        for x, y in invalid_points:
            with self.subTest(x=x, y=y):
                with self.assertRaises(ValueError):
                    mapper.map_coordinates(x, y)

    def test_from_mapping_combines_sensitivity_and_mouse_speed(self) -> None:
        """Persisted mouse speed acts as a multiplier for cursor sensitivity."""
        config = CursorConfig.from_mapping(
            {"sensitivity": 1.5, "mouse_speed": 2.0, "smoothing": {"name": "none"}}
        )
        self.assertEqual(config.sensitivity, 3.0)
        with self.assertRaises(ValueError):
            CursorConfig.from_mapping({"smoothing": []})

    def test_empty_monitor_list_and_invalid_monitor_dimensions_fail(self) -> None:
        with self.assertRaises(CursorMappingError):
            CursorMapper(monitor_provider=lambda: [])
        with self.assertRaises(ValueError):
            MonitorInfo(0, 0, 0, 10)

    def test_cursor_config_rejects_invalid_ranges(self) -> None:
        for kwargs in (
            {"monitor_index": -1},
            {"sensitivity": 0},
            {"dead_zone": 0.5},
            {"edge_padding": 0.5},
            {"acceleration": -1},
            {"max_cursor_step_px": 0},
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                CursorConfig(**kwargs)

    def test_move_cursor_wraps_pointer_access_errors(self) -> None:
        mapper = self.build_mapper(
            cursor_position_provider=lambda: (_ for _ in ()).throw(OSError("denied")),
        )
        with self.assertRaises(CursorMappingError, match="read"):
            mapper.move_cursor(0.5, 0.5)

        mapper = self.build_mapper(
            cursor_position_provider=lambda: (200, 200),
            cursor_mover=lambda _x, _y: (_ for _ in ()).throw(OSError("denied")),
        )
        with self.assertRaises(CursorMappingError, match="move"):
            mapper.move_cursor(0.5, 0.5)
        self.assertIsNone(mapper._last_camera)

    def test_os_helpers_wrap_backend_import_and_monitor_failures(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        screeninfo = ModuleType("screeninfo")
        screeninfo.get_monitors = lambda: [
            SimpleNamespace(
                x=0,
                y=0,
                width=100,
                height=80,
                name=None,
                is_primary=True,
            )
        ]
        monkeypatch.setitem(sys.modules, "screeninfo", screeninfo)
        monitors = CursorMapper._detect_monitors()
        self.assertEqual(len(monitors), 1)
        self.assertEqual(monitors[0].name, "")
        self.assertTrue(monitors[0].is_primary)
        screeninfo.get_monitors = lambda: (_ for _ in ()).throw(RuntimeError("bad"))
        with self.assertRaises(CursorMappingError):
            CursorMapper._detect_monitors()

        pyautogui = ModuleType("pyautogui")
        pyautogui.moveTo = lambda x, y: (x, y)
        pyautogui.position = lambda: SimpleNamespace(x=10.8, y=20.2)
        monkeypatch.setitem(sys.modules, "pyautogui", pyautogui)
        CursorMapper._move_os_cursor(1, 2)
        self.assertEqual(CursorMapper._get_os_cursor_position(), (10, 20))

        monkeypatch.setitem(sys.modules, "pyautogui", None)
        with self.assertRaises(CursorMappingError):
            CursorMapper._move_os_cursor(1, 2)
        with self.assertRaises(CursorMappingError):
            CursorMapper._get_os_cursor_position()


if __name__ == "__main__":
    unittest.main()
