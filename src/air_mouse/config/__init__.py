"""Configuration loading and access interfaces."""

from air_mouse.config.loader import load_settings
from air_mouse.config.manager import SettingsManager

__all__ = ["SettingsManager", "load_settings"]

