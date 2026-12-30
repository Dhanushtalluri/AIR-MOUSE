"""MouseController tests using an in-memory backend, never desktop input."""

from __future__ import annotations

from typing import Any

import pytest
from pynput.mouse import Button

import air_mouse.controls.mouse_controller as controller_module
from air_mouse.controls import MouseButton, MouseController
from air_mouse.exceptions import MouseControllerError


class FakeMouseBackend:
    """Record pynput-shaped operations and optionally fail selected calls."""

    def __init__(self) -> None:
        self._position = (0, 0)
        self.calls: list[tuple[Any, ...]] = []
        self.fail_on: str | None = None

    @property
    def position(self) -> tuple[int, int]:
        if self.fail_on == "position":
            raise RuntimeError("position denied")
        return self._position

    @position.setter
    def position(self, value: tuple[int, int]) -> None:
        if self.fail_on == "position":
            raise RuntimeError("position denied")
        self._position = value
        self.calls.append(("move_to", *value))

    def move(self, dx: int, dy: int) -> None:
        if self.fail_on == "move":
            raise RuntimeError("move denied")
        self._position = (self._position[0] + dx, self._position[1] + dy)
        self.calls.append(("move_by", dx, dy))

    def click(self, button: Button, count: int = 1) -> None:
        if self.fail_on == "click":
            raise RuntimeError("click denied")
        self.calls.append(("click", button, count))

    def press(self, button: Button) -> None:
        if self.fail_on == "press":
            raise RuntimeError("press denied")
        self.calls.append(("press", button))

    def release(self, button: Button) -> None:
        if self.fail_on == "release":
            raise RuntimeError("release denied")
        self.calls.append(("release", button))

    def scroll(self, dx: int, dy: int) -> None:
        if self.fail_on == "scroll":
            raise RuntimeError("scroll denied")
        self.calls.append(("scroll", dx, dy))


def test_absolute_relative_move_and_button_clicks() -> None:
    backend = FakeMouseBackend()
    mouse = MouseController(backend)
    assert mouse.position == (0, 0)
    assert mouse.move_to(20, 30) == (20, 30)
    assert mouse.move_by(4, -5) == (24, 25)
    mouse.left_click()
    mouse.right_click()
    mouse.middle_click()
    mouse.double_click("right")
    assert backend.calls[-4:] == [
        ("click", Button.left, 1),
        ("click", Button.right, 1),
        ("click", Button.middle, 1),
        ("click", Button.right, 2),
    ]
    mouse.close()


def test_down_up_drag_and_cleanup_release_held_buttons() -> None:
    backend = FakeMouseBackend()
    mouse = MouseController(backend)
    mouse.mouse_down(MouseButton.LEFT)
    assert mouse.pressed_buttons == (Button.left,)
    mouse.mouse_up("left")
    assert mouse.pressed_buttons == ()
    assert mouse.drag_to(100, 200) == (100, 200)
    assert mouse.drag_by(3, 4, "middle") == (103, 204)
    mouse.mouse_down("right")
    mouse.close()
    assert ("release", Button.right) in backend.calls
    assert mouse.pressed_buttons == ()
    mouse.close()


def test_scroll_axes_and_context_manager_cleanup() -> None:
    backend = FakeMouseBackend()
    with MouseController(backend) as mouse:
        mouse.scroll(dx=2, dy=-3)
        mouse.vertical_scroll(5)
        mouse.horizontal_scroll(-4)
        mouse.mouse_down("middle")
    assert ("scroll", 2, -3) in backend.calls
    assert ("scroll", 0, 5) in backend.calls
    assert ("scroll", -4, 0) in backend.calls
    assert backend.calls[-1] == ("release", Button.middle)


@pytest.mark.parametrize(
    ("method", "args", "error"),
    [
        ("move_to", (True, 0), TypeError),
        ("move_by", (0.5, 0), TypeError),
        ("click", ("not-a-button",), ValueError),
        ("click", ("left", 0), ValueError),
        ("scroll", (0, False), TypeError),
    ],
)
def test_invalid_mouse_inputs_are_rejected(
    method: str,
    args: tuple[object, ...],
    error: type[Exception],
) -> None:
    mouse = MouseController(FakeMouseBackend())
    with pytest.raises(error):
        getattr(mouse, method)(*args)
    mouse.close()


def test_backend_errors_are_wrapped_and_closed_controller_rejects_use() -> None:
    backend = FakeMouseBackend()
    mouse = MouseController(backend)
    backend.fail_on = "click"
    with pytest.raises(MouseControllerError, match="Unable to click"):
        mouse.click()
    backend.fail_on = None
    mouse.close()
    with pytest.raises(MouseControllerError, match="closed"):
        mouse.move_to(0, 0)


def test_close_reports_failure_to_release_a_held_button() -> None:
    backend = FakeMouseBackend()
    mouse = MouseController(backend)
    mouse.mouse_down()
    backend.fail_on = "release"
    with pytest.raises(MouseControllerError, match="could not be released"):
        mouse.close()
    with pytest.raises(MouseControllerError, match="closed"):
        mouse.mouse_up()


def test_default_backend_initialization_failure_is_normalized(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail_to_create() -> FakeMouseBackend:
        raise OSError("desktop unavailable")

    monkeypatch.setattr(controller_module, "PynputController", fail_to_create)
    with pytest.raises(MouseControllerError, match="initialize"):
        MouseController()

