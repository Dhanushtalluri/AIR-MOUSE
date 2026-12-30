"""Structural interface for a mouse backend."""

from typing import Protocol

from pynput.mouse import Button


class MouseBackend(Protocol):
    """Operations required from a compatible pynput-style mouse backend."""

    @property
    def position(self) -> tuple[int, int]:
        """Get the current pointer coordinates."""
        ...

    @position.setter
    def position(self, value: tuple[int, int]) -> None:
        """Move the pointer to absolute coordinates."""
        ...

    def move(self, dx: int, dy: int) -> None:
        """Move the pointer by a relative offset."""
        ...

    def click(self, button: Button, count: int = 1) -> None:
        """Click a button a specified number of times."""
        ...

    def press(self, button: Button) -> None:
        """Press and hold a mouse button."""
        ...

    def release(self, button: Button) -> None:
        """Release a mouse button."""
        ...

    def scroll(self, dx: int, dy: int) -> None:
        """Send horizontal and vertical scroll deltas."""
        ...
