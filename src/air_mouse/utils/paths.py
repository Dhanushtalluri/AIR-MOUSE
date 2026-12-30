"""Filesystem path helpers used by the application foundation."""

from pathlib import Path


def project_path(path: str | Path) -> Path:
    """Resolve a path relative to the current working directory when needed."""
    candidate = Path(path).expanduser()
    if candidate.is_absolute():
        return candidate.resolve()
    working_directory_path = (Path.cwd() / candidate).resolve()
    if working_directory_path.exists():
        return working_directory_path
    project_root = Path(__file__).resolve().parents[3]
    project_relative_path = (project_root / candidate).resolve()
    if project_relative_path.exists():
        return project_relative_path
    return working_directory_path


def package_settings_path() -> Path:
    """Return the default settings file shipped inside the Python package."""
    return Path(__file__).resolve().parents[1] / "settings.yaml"

