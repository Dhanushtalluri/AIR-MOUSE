"""Filesystem helper tests with no dependence on the current working directory."""

from pathlib import Path

from air_mouse.utils import package_settings_path, project_path


def test_project_path_resolves_absolute_and_relative_paths(
    tmp_path: Path,
    monkeypatch,
) -> None:
    monkeypatch.chdir(tmp_path)
    assert project_path("configs/app.yaml") == (tmp_path / "configs/app.yaml").resolve()
    absolute = tmp_path / "absolute.yaml"
    assert project_path(absolute) == absolute.resolve()


def test_package_settings_path_points_to_packaged_yaml() -> None:
    path = package_settings_path()
    assert path.name == "settings.yaml"
    assert path.is_file()

