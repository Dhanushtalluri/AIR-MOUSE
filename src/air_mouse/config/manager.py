"""Validated, automatically persisted YAML settings management."""

from __future__ import annotations

import copy
import logging
import math
import os
import sys
import tempfile
import threading
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml

from air_mouse.config.loader import load_settings
from air_mouse.exceptions import ConfigurationError
from air_mouse.utils.paths import package_settings_path

Settings = dict[str, Any]
LOGGER = logging.getLogger(__name__)


class SettingsManager:
    """Load, validate, update, and atomically save application YAML settings.

    When no path is supplied, user preferences live in the platform's standard
    per-user configuration directory. A malformed file is preserved with a
    timestamped ``.corrupt-*`` suffix and replaced with validated defaults.
    Every successful update is saved automatically.
    """

    def __init__(
        self,
        path: str | Path | None = None,
        *,
        defaults_path: str | Path | None = None,
    ) -> None:
        """Initialize the manager and load user preferences immediately."""
        self.path = Path(path).expanduser() if path else self.default_user_path()
        self.defaults_path = (
            Path(defaults_path) if defaults_path else package_settings_path()
        )
        self._lock = threading.RLock()
        try:
            self._defaults = load_settings(self.defaults_path)
        except ConfigurationError as error:
            raise ConfigurationError(
                f"Packaged settings defaults are invalid: {error}"
            ) from error
        self._settings = self._load_or_recover()

    @staticmethod
    def default_user_path() -> Path:
        """Return the platform-specific user settings file path."""
        if os.name == "nt":
            base = Path(os.environ.get("APPDATA", Path.home() / "AppData/Roaming"))
        elif sys.platform == "darwin":
            base = Path.home() / "Library/Application Support"
        else:
            base = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
        return base / "ai-gesture-mouse" / "settings.yaml"

    def load(self) -> Settings:
        """Return a defensive copy of the active settings mapping."""
        with self._lock:
            return copy.deepcopy(self._settings)

    def defaults(self) -> Settings:
        """Return a defensive copy of the packaged default configuration."""
        with self._lock:
            return copy.deepcopy(self._defaults)

    def save(self, settings: Settings | None = None) -> Settings:
        """Validate and atomically persist all settings or the current mapping."""
        with self._lock:
            candidate = copy.deepcopy(
                settings if settings is not None else self._settings
            )
            candidate = self._merge(self._defaults, candidate)
            self._normalize_legacy_theme(candidate)
            self.validate(candidate)
            self._write_atomic(candidate)
            self._settings = candidate
            return copy.deepcopy(self._settings)

    def update(self, changes: Settings) -> Settings:
        """Deep-merge changes and save them immediately."""
        if not isinstance(changes, dict):
            raise ConfigurationError("Settings updates must be a mapping.")
        with self._lock:
            candidate = self._merge(self._settings, changes)
            return self.save(candidate)

    def reload(self) -> Settings:
        """Reload preferences from disk, applying recovery if the YAML is corrupt."""
        with self._lock:
            self._settings = self._load_or_recover()
            return copy.deepcopy(self._settings)

    @staticmethod
    def validate(settings: Settings) -> None:
        """Validate all public preference groups and their supported ranges."""
        if not isinstance(settings, dict):
            raise ConfigurationError("The settings document must be a YAML mapping.")
        camera = _mapping(settings, "camera")
        if camera.get("device_index") is not None:
            _integer(camera["device_index"], "camera.device_index", minimum=0)
        if camera.get("resolution") not in {"720p", "1080p"}:
            raise ConfigurationError("camera.resolution must be 720p or 1080p.")
        _integer(camera.get("frames_per_second"), "camera.frames_per_second", 1, 120)

        cursor = _mapping(settings, "cursor")
        _integer(cursor.get("monitor_index"), "cursor.monitor_index", minimum=0)
        _number(cursor.get("sensitivity"), "cursor.sensitivity", 0.000001)
        _number(cursor.get("mouse_speed"), "cursor.mouse_speed", 0.1, maximum=8)
        _number(cursor.get("dead_zone"), "cursor.dead_zone", 0, exclusive_max=0.5)
        _number(cursor.get("edge_padding"), "cursor.edge_padding", 0, exclusive_max=0.5)
        _number(cursor.get("acceleration"), "cursor.acceleration", 0)
        _integer(cursor.get("max_cursor_step_px"), "cursor.max_cursor_step_px", 1)
        smoothing = _mapping(cursor, "smoothing")
        supported_filters = {"none", "moving_average", "ema", "one_euro", "kalman"}
        if smoothing.get("name") not in supported_filters:
            raise ConfigurationError("cursor.smoothing.name is not a supported filter.")
        _integer(smoothing.get("window_size"), "cursor.smoothing.window_size", 1)
        _number(
            smoothing.get("alpha"),
            "cursor.smoothing.alpha",
            0,
            exclusive_min=True,
            maximum=1,
        )
        for key in ("min_cutoff", "derivative_cutoff", "measurement_noise"):
            _number(
                smoothing.get(key),
                f"cursor.smoothing.{key}",
                0,
                exclusive_min=True,
            )
        _number(smoothing.get("beta"), "cursor.smoothing.beta", 0)
        _number(smoothing.get("process_noise"), "cursor.smoothing.process_noise", 0)

        tracking = _mapping(settings, "hand_tracking")
        _integer(tracking.get("num_hands"), "hand_tracking.num_hands", 1, 2)
        model_path = tracking.get("model_path")
        if not isinstance(model_path, str) or not model_path.strip():
            raise ConfigurationError(
                "hand_tracking.model_path must be a non-empty string."
            )
        for key in (
            "min_hand_detection_confidence",
            "min_hand_presence_confidence",
            "min_tracking_confidence",
        ):
            _number(tracking.get(key), f"hand_tracking.{key}", 0, maximum=1)

        _validate_gestures(settings)
        ui = _mapping(settings, "ui")
        if ui.get("theme") not in {"dark", "light"}:
            raise ConfigurationError("ui.theme must be 'dark' or 'light'.")
        overlay = _mapping(ui, "overlay")
        for key in ("enabled", "show_landmarks", "show_fps"):
            if not isinstance(overlay.get(key), bool):
                raise ConfigurationError(f"ui.overlay.{key} must be a boolean.")
        _validate_profiles(settings)

    def _load_or_recover(self) -> Settings:
        """Load and merge the user file; preserve and recover invalid YAML."""
        if not self.path.exists():
            initial = self._merge(self._defaults, {})
            self._settings = initial
            return self.save(initial)
        try:
            user_settings = load_settings(self.path)
            candidate = self._merge(self._defaults, user_settings)
            self._normalize_legacy_theme(candidate)
            self.validate(candidate)
            return self.save(candidate) if candidate != user_settings else candidate
        except (ConfigurationError, TypeError, ValueError, KeyError) as error:
            backup = self._preserve_corrupt_file()
            recovered = self._merge(self._defaults, {})
            self._settings = recovered
            saved = self.save(recovered)
            LOGGER.warning(
                "Recovered invalid settings file %s from defaults; "
                "preserved copy: %s (%s)",
                self.path,
                backup,
                error,
            )
            return saved

    def _preserve_corrupt_file(self) -> Path | None:
        """Move a bad user settings file aside before writing fresh defaults."""
        if not self.path.exists():
            return None
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        backup = self.path.with_name(f"{self.path.name}.corrupt-{stamp}")
        try:
            self.path.replace(backup)
            return backup
        except OSError as error:
            raise ConfigurationError(
                f"Cannot preserve corrupted settings file {self.path}: {error}"
            ) from error

    def _write_atomic(self, settings: Settings) -> None:
        """Write YAML to a sibling temporary file, then atomically replace target."""
        temporary_name: str | None = None
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(
                "w", encoding="utf-8", newline="\n", dir=self.path.parent,
                prefix=f".{self.path.name}.", suffix=".tmp", delete=False,
            ) as output:
                temporary_name = output.name
                yaml.safe_dump(settings, output, sort_keys=False, allow_unicode=True)
                output.flush()
                os.fsync(output.fileno())
            Path(temporary_name).replace(self.path)
        except (OSError, yaml.YAMLError) as error:
            raise ConfigurationError(
                f"Unable to save settings to {self.path}: {error}"
            ) from error
        finally:
            if temporary_name:
                Path(temporary_name).unlink(missing_ok=True)

    @staticmethod
    def _merge(base: Settings, updates: Settings) -> Settings:
        """Recursively merge mappings, replacing scalar and sequence values."""
        result = copy.deepcopy(base)
        for key, value in updates.items():
            if isinstance(value, dict) and isinstance(result.get(key), dict):
                result[key] = SettingsManager._merge(result[key], value)
            else:
                result[key] = copy.deepcopy(value)
        return result

    @staticmethod
    def _normalize_legacy_theme(settings: Settings) -> None:
        """Move the pre-manager top-level theme key to the UI section."""
        if "theme" in settings:
            ui = settings.setdefault("ui", {})
            if isinstance(ui, dict):
                ui["theme"] = settings.pop("theme")


def _mapping(parent: dict[str, Any], key: str) -> dict[str, Any]:
    """Return a required nested mapping with a path-aware validation error."""
    value = parent.get(key)
    if not isinstance(value, dict):
        raise ConfigurationError(f"{key} must be a YAML mapping.")
    return value


def _integer(
    value: Any,
    path: str,
    minimum: int,
    maximum: int | None = None,
) -> None:
    """Validate an integer range while rejecting booleans."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise ConfigurationError(f"{path} must be an integer.")
    if value < minimum or (maximum is not None and value > maximum):
        raise ConfigurationError(f"{path} is outside the supported range.")


def _number(
    value: Any,
    path: str,
    minimum: float,
    *,
    maximum: float | None = None,
    exclusive_min: bool = False,
    exclusive_max: float | None = None,
) -> None:
    """Validate finite numeric values with inclusive or exclusive limits."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ConfigurationError(f"{path} must be a number.")
    if not math.isfinite(value):
        raise ConfigurationError(f"{path} must be finite.")
    if value < minimum or (exclusive_min and value == minimum):
        raise ConfigurationError(f"{path} is below the supported range.")
    if maximum is not None and value > maximum:
        raise ConfigurationError(f"{path} is above the supported range.")
    if exclusive_max is not None and value >= exclusive_max:
        raise ConfigurationError(f"{path} must be less than {exclusive_max}.")


def _validate_gestures(settings: Settings) -> None:
    """Validate recognizer thresholds and per-gesture action policies."""
    raw_thresholds = _mapping(settings, "gesture_detection")
    from air_mouse.gestures.detectors.config import GestureDetectionConfig

    try:
        GestureDetectionConfig.from_mapping(raw_thresholds)
    except (TypeError, ValueError) as error:
        raise ConfigurationError(
            f"Invalid gesture_detection settings: {error}"
        ) from error
    engine = _mapping(settings, "gesture_engine")
    gestures = _mapping(engine, "gestures")
    for name, value in gestures.items():
        if not isinstance(value, dict):
            raise ConfigurationError(
                f"gesture_engine.gestures.{name} must be a mapping."
            )
        _number(
            value.get("confidence_threshold"),
            f"gestures.{name}.confidence_threshold",
            0,
            maximum=1,
        )
        _number(
            value.get("cooldown_seconds"),
            f"gestures.{name}.cooldown_seconds",
            0,
        )
        _integer(value.get("priority"), f"gestures.{name}.priority", 0, 100)
        if "enabled" in value and not isinstance(value["enabled"], bool):
            raise ConfigurationError(f"gestures.{name}.enabled must be a boolean.")


def _validate_profiles(settings: Settings) -> None:
    """Validate named profile mappings and the active profile reference."""
    profiles = _mapping(settings, "profiles")
    items = _mapping(profiles, "items")
    active = profiles.get("active")
    if not isinstance(active, str) or active not in items:
        raise ConfigurationError("profiles.active must name a configured profile.")
    for name, profile in items.items():
        if not isinstance(name, str) or not name.strip():
            raise ConfigurationError("Profile names must be non-empty strings.")
        if not isinstance(profile, dict):
            raise ConfigurationError(f"profiles.items.{name} must be a mapping.")
        if not isinstance(profile.get("description", ""), str):
            raise ConfigurationError(f"profiles.items.{name}.description must be text.")
        if not isinstance(profile.get("settings", {}), dict):
            raise ConfigurationError(
                f"profiles.items.{name}.settings must be a mapping."
            )

