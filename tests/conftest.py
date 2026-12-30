"""Test configuration for the repository's ``src`` package layout."""

import sys
from enum import Enum
from types import ModuleType
from pathlib import Path

SOURCE_ROOT = Path(__file__).resolve().parents[1] / "src"
if str(SOURCE_ROOT) not in sys.path:
    sys.path.insert(0, str(SOURCE_ROOT))


try:
    from pynput.mouse import Button as _PynputButton
except Exception:
    # Unit tests inject a backend; avoid importing platform-specific input drivers.
    class _PynputButton(Enum):
        left = "left"
        right = "right"
        middle = "middle"

    class _PynputController:
        def __init__(self) -> None:
            raise RuntimeError("The real mouse backend is not used by unit tests.")

    mouse_module = ModuleType("pynput.mouse")
    mouse_module.Button = _PynputButton
    mouse_module.Controller = _PynputController
    package_module = ModuleType("pynput")
    package_module.mouse = mouse_module
    sys.modules["pynput"] = package_module
    sys.modules["pynput.mouse"] = mouse_module
