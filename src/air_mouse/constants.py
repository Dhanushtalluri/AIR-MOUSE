"""Shared application constants."""

from pathlib import Path

APP_NAME = "AI Gesture Mouse"
PACKAGE_NAME = "air_mouse"
DEFAULT_SETTINGS_FILENAME = "settings.yaml"
DEFAULT_LOG_LEVEL = "INFO"
DEFAULT_LOG_FORMAT = "%(asctime)s | %(levelname)s | %(name)s | %(message)s"
DEFAULT_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"
DEFAULT_LOG_FILE = Path("logs") / "air_mouse.log"

