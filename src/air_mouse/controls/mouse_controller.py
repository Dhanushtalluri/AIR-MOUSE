"""Thread-safe, reusable mouse actions implemented with pynput."""

from __future__ import annotations

import threading
from collections.abc import Callable
from typing import TypeVar

from pynput.mouse import Button, Controller as PynputController

from air_mouse.controls.models import MouseButton
from air_mouse.controls.protocols import MouseBackend
from air_mouse.exceptions import MouseControllerError

T = TypeVar("T")
ButtonInput = MouseButton | Button | str


class MouseController:
    """Provide reusable pointer movement, button, drag, and scroll operations.

    A controller instance serializes its operations and tracks held buttons so they
    can be released by ``mouse_up()``, ``close()``, or context-manager cleanup. A
    backend may be injected for integration with another controller or for isolated
    tests; the default backend is ``pynput.mouse.Controller``.
    """

    _BUTTONS: dict[MouseButton, Button] = {
        MouseButton.LEFT: Button.left,
        MouseButton.RIGHT: Button.right,
        MouseButton.MIDDLE: Button.middle,
    }

    def __init__(self, backend: MouseBackend | None = None) -> None:
        """Create a controller backed by pynput or an injected compatible object."""
        try:
            self._backend = backend if backend is not None else PynputController()
        except Exception as error:
            raise MouseControllerError(
                "Unable to initialize the pynput mouse controller."
            ) from error
        self._lock = threading.RLock()
        self._pressed_buttons: set[Button] = set()
        self._closed = False

    @property
    def position(self) -> tuple[int, int]:
        """Return the current pointer position in screen coordinates."""
        return self._perform(lambda: self._backend.position, "read mouse position")

    @property
    def pressed_buttons(self) -> tuple[Button, ...]:
        """Return buttons currently held through this controller instance."""
        with self._lock:
            return tuple(self._pressed_buttons)

    def move_to(self, x: int, y: int) -> tuple[int, int]:
        """Move the pointer to an absolute screen position."""
        self._validate_integer("x", x)
        self._validate_integer("y", y)
        position = (x, y)
        self._perform(
            lambda: setattr(self._backend, "position", position),
            "move mouse pointer",
        )
        return position

    def move_by(self, dx: int, dy: int) -> tuple[int, int]:
        """Move the pointer by a relative pixel offset and return its new position."""
        self._validate_integer("dx", dx)
        self._validate_integer("dy", dy)

        def operation() -> tuple[int, int]:
            self._backend.move(dx, dy)
            return self._backend.position

        return self._perform(operation, "move mouse pointer relatively")

    def click(self, button: ButtonInput = MouseButton.LEFT, count: int = 1) -> None:
        """Click the selected button ``count`` times."""
        resolved_button = self._resolve_button(button)
        self._validate_integer("count", count)
        if count <= 0:
            raise ValueError("count must be greater than zero.")
        self._perform(
            lambda: self._backend.click(resolved_button, count),
            f"click {resolved_button.name.lower()} mouse button",
        )

    def left_click(self) -> None:
        """Perform one left-button click."""
        self.click(MouseButton.LEFT)

    def right_click(self) -> None:
        """Perform one right-button click."""
        self.click(MouseButton.RIGHT)

    def middle_click(self) -> None:
        """Perform one middle-button click."""
        self.click(MouseButton.MIDDLE)

    def double_click(self, button: ButtonInput = MouseButton.LEFT) -> None:
        """Perform a double click with the selected button."""
        self.click(button, count=2)

    def mouse_down(self, button: ButtonInput = MouseButton.LEFT) -> None:
        """Press and hold the selected button."""
        resolved_button = self._resolve_button(button)

        def operation() -> None:
            self._backend.press(resolved_button)
            self._pressed_buttons.add(resolved_button)

        self._perform(operation, f"press {resolved_button.name.lower()} mouse button")

    def mouse_up(self, button: ButtonInput = MouseButton.LEFT) -> None:
        """Release the selected button if it is held."""
        resolved_button = self._resolve_button(button)

        def operation() -> None:
            self._backend.release(resolved_button)
            self._pressed_buttons.discard(resolved_button)

        self._perform(operation, f"release {resolved_button.name.lower()} mouse button")

    def drag_to(
        self,
        x: int,
        y: int,
        button: ButtonInput = MouseButton.LEFT,
    ) -> tuple[int, int]:
        """Hold a button while moving to an absolute position, then release it."""
        self._validate_integer("x", x)
        self._validate_integer("y", y)
        resolved_button = self._resolve_button(button)
        with self._lock:
            self.mouse_down(resolved_button)
            try:
                return self.move_to(x, y)
            finally:
                self.mouse_up(resolved_button)

    def drag_by(
        self,
        dx: int,
        dy: int,
        button: ButtonInput = MouseButton.LEFT,
    ) -> tuple[int, int]:
        """Hold a button while moving by a relative offset, then release it."""
        self._validate_integer("dx", dx)
        self._validate_integer("dy", dy)
        resolved_button = self._resolve_button(button)
        with self._lock:
            self.mouse_down(resolved_button)
            try:
                return self.move_by(dx, dy)
            finally:
                self.mouse_up(resolved_button)

    def scroll(self, dx: int = 0, dy: int = 0) -> None:
        """Scroll horizontally by ``dx`` and vertically by ``dy`` steps."""
        self._validate_integer("dx", dx)
        self._validate_integer("dy", dy)
        self._perform(
            lambda: self._backend.scroll(dx, dy),
            "scroll mouse wheel",
        )

    def vertical_scroll(self, amount: int) -> None:
        """Scroll vertically; positive values scroll up in pynput."""
        self.scroll(dy=amount)

    def horizontal_scroll(self, amount: int) -> None:
        """Scroll horizontally using the backend's horizontal wheel axis."""
        self.scroll(dx=amount)

    def close(self) -> None:
        """Release buttons held by this instance and close it idempotently."""
        with self._lock:
            if self._closed:
                return
            failures: list[MouseControllerError] = []
            for button in tuple(self._pressed_buttons):
                try:
                    self.mouse_up(button)
                except MouseControllerError as error:
                    failures.append(error)
                    self._pressed_buttons.discard(button)
            self._closed = True
        if failures:
            raise MouseControllerError(
                "One or more held mouse buttons could not be released."
            ) from failures[0]

    def __enter__(self) -> "MouseController":
        """Return the controller for context-manager use."""
        with self._lock:
            self._ensure_open()
        return self

    def __exit__(self, *_: object) -> None:
        """Release held buttons when leaving a context manager."""
        self.close()

    def _perform(self, operation: Callable[[], T], description: str) -> T:
        """Serialize a backend operation and normalize platform errors."""
        with self._lock:
            self._ensure_open()
            try:
                return operation()
            except MouseControllerError:
                raise
            except Exception as error:
                raise MouseControllerError(f"Unable to {description}.") from error

    def _ensure_open(self) -> None:
        """Reject operations after controller cleanup."""
        if self._closed:
            raise MouseControllerError("MouseController is closed.")

    @classmethod
    def _resolve_button(cls, button: ButtonInput) -> Button:
        """Resolve a portable button enum or string to a pynput button."""
        if isinstance(button, Button):
            return button
        try:
            portable_button = (
                button if isinstance(button, MouseButton) else MouseButton(button)
            )
            return cls._BUTTONS[portable_button]
        except (KeyError, ValueError, TypeError) as error:
            raise ValueError(f"Unsupported mouse button: {button!r}") from error

    @staticmethod
    def _validate_integer(name: str, value: int) -> None:
        """Require integer coordinates and scroll offsets."""
        if isinstance(value, bool) or not isinstance(value, int):
            raise TypeError(f"{name} must be an integer.")
