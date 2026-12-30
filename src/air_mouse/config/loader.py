"""Load YAML application settings into a validated mapping."""

from collections.abc import Mapping
from pathlib import Path
from typing import Any

import yaml

from air_mouse.exceptions import ConfigurationError
from air_mouse.utils.paths import package_settings_path

Settings = dict[str, Any]


def load_settings(path: str | Path | None = None) -> Settings:
    """Load settings from ``path`` or the settings bundled with the package.

    Args:
        path: Optional path to a YAML settings file.

    Returns:
        A dictionary containing the parsed settings.

    Raises:
        ConfigurationError: If the file is missing, invalid, or not a mapping.
    """
    settings_path = Path(path) if path is not None else package_settings_path()
    if not settings_path.is_file():
        raise ConfigurationError(f"Settings file does not exist: {settings_path}")

    try:
        with settings_path.open("r", encoding="utf-8") as settings_file:
            loaded: object = yaml.safe_load(settings_file)
    except (OSError, yaml.YAMLError) as error:
        raise ConfigurationError(
            f"Unable to read settings from {settings_path}: {error}"
        ) from error

    if loaded is None:
        return {}
    if not isinstance(loaded, Mapping):
        raise ConfigurationError("The settings document must contain a YAML mapping.")
    return dict(loaded)

