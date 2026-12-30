"""YAML loader and SettingsManager persistence, validation, and recovery tests."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from air_mouse.config import SettingsManager, load_settings
from air_mouse.exceptions import ConfigurationError


def test_load_settings_reads_mapping_and_empty_document(tmp_path: Path) -> None:
    valid = tmp_path / "valid.yaml"
    valid.write_text("camera:\n  resolution: 1080p\n", encoding="utf-8")
    assert load_settings(valid) == {"camera": {"resolution": "1080p"}}
    empty = tmp_path / "empty.yaml"
    empty.write_text("# no preferences yet\n", encoding="utf-8")
    assert load_settings(empty) == {}


@pytest.mark.parametrize("content", ["[1, 2]", "camera: [unclosed", "42"])
def test_load_settings_rejects_non_mapping_and_malformed_yaml(
    tmp_path: Path,
    content: str,
) -> None:
    path = tmp_path / "invalid.yaml"
    path.write_text(content, encoding="utf-8")
    with pytest.raises(ConfigurationError):
        load_settings(path)


def test_load_settings_rejects_missing_path(tmp_path: Path) -> None:
    with pytest.raises(ConfigurationError, match="does not exist"):
        load_settings(tmp_path / "missing.yaml")


def test_manager_loads_defaults_autosaves_and_reloads(tmp_path: Path) -> None:
    path = tmp_path / "prefs" / "settings.yaml"
    manager = SettingsManager(path)
    assert path.is_file()
    assert manager.load()["ui"]["theme"] == "dark"

    changed = manager.update(
        {"camera": {"resolution": "1080p"}, "ui": {"theme": "light"}}
    )
    assert changed["camera"]["resolution"] == "1080p"
    assert changed["ui"]["theme"] == "light"
    saved = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert saved["camera"]["resolution"] == "1080p"
    reloaded = SettingsManager(path)
    assert reloaded.load() == changed
    assert reloaded.defaults()["camera"]["resolution"] == "720p"


@pytest.mark.parametrize(
    "changes",
    [
        {"camera": {"resolution": "4k"}},
        {"camera": {"frames_per_second": 0}},
        {"cursor": {"sensitivity": -1}},
        {"cursor": {"mouse_speed": 10}},
        {"cursor": {"smoothing": {"name": "made_up"}}},
        {"hand_tracking": {"num_hands": 4}},
        {"gesture_detection": {"minimum_hand_confidence": 1.5}},
        {"gesture_engine": {"gestures": {"click": {"priority": 101}}}},
        {"ui": {"theme": "blue"}},
        {"ui": {"overlay": {"enabled": "yes"}}},
        {"profiles": {"active": "missing"}},
        {"gesture_engine": {"gestures": {"click": {"enabled": "yes"}}}},
    ],
)
def test_manager_rejects_invalid_settings_without_overwriting_file(
    tmp_path: Path,
    changes: dict[str, object],
) -> None:
    path = tmp_path / "settings.yaml"
    manager = SettingsManager(path)
    original = path.read_text(encoding="utf-8")
    with pytest.raises(ConfigurationError):
        manager.update(changes)
    assert path.read_text(encoding="utf-8") == original


def test_manager_preserves_corrupt_file_and_recovers_defaults(tmp_path: Path) -> None:
    path = tmp_path / "settings.yaml"
    path.write_text("camera: [unfinished", encoding="utf-8")
    manager = SettingsManager(path)

    backups = list(tmp_path.glob("settings.yaml.corrupt-*"))
    assert len(backups) == 1
    assert backups[0].read_text(encoding="utf-8") == "camera: [unfinished"
    assert manager.load()["camera"]["resolution"] == "720p"
    assert yaml.safe_load(path.read_text(encoding="utf-8"))["ui"]["theme"] == "dark"


def test_manager_recovers_semantically_invalid_settings(tmp_path: Path) -> None:
    path = tmp_path / "settings.yaml"
    path.write_text("camera:\n  resolution: 4k\n", encoding="utf-8")
    manager = SettingsManager(path)
    assert manager.load()["camera"]["resolution"] == "720p"
    assert len(list(tmp_path.glob("settings.yaml.corrupt-*"))) == 1


def test_manager_migrates_legacy_theme_key(tmp_path: Path) -> None:
    path = tmp_path / "settings.yaml"
    old_config = load_settings()
    old_config.pop("ui")
    old_config["theme"] = "light"
    path.write_text(yaml.safe_dump(old_config), encoding="utf-8")
    manager = SettingsManager(path)
    assert manager.load()["ui"]["theme"] == "light"
    assert "theme" not in yaml.safe_load(path.read_text(encoding="utf-8"))

