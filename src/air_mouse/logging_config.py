"""Application logging setup."""

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any

from air_mouse.constants import (
    DEFAULT_DATE_FORMAT,
    DEFAULT_LOG_FILE,
    DEFAULT_LOG_FORMAT,
    DEFAULT_LOG_LEVEL,
)
from air_mouse.exceptions import LoggingConfigurationError
from air_mouse.utils.paths import project_path


def configure_logging(settings: dict[str, Any] | None = None) -> None:
    """Configure root logging with console output and optional rotating file output.

    The function is safe to call more than once; existing root handlers are replaced.
    """
    logging_settings = (settings or {}).get("logging", {})
    if not isinstance(logging_settings, dict):
        raise LoggingConfigurationError("The 'logging' setting must be a mapping.")

    level_name = str(logging_settings.get("level", DEFAULT_LOG_LEVEL)).upper()
    level = getattr(logging, level_name, None)
    if not isinstance(level, int):
        raise LoggingConfigurationError(f"Unknown logging level: {level_name}")

    formatter = logging.Formatter(
        fmt=str(logging_settings.get("format", DEFAULT_LOG_FORMAT)),
        datefmt=str(logging_settings.get("date_format", DEFAULT_DATE_FORMAT)),
    )
    handlers: list[logging.Handler] = [logging.StreamHandler()]
    file_value = logging_settings.get("file", str(DEFAULT_LOG_FILE))
    if file_value:
        log_path = project_path(Path(str(file_value)))
        try:
            log_path.parent.mkdir(parents=True, exist_ok=True)
            file_handler = RotatingFileHandler(
                log_path,
                maxBytes=5_000_000,
                backupCount=3,
                encoding="utf-8",
            )
        except OSError as error:
            raise LoggingConfigurationError(
                f"Unable to create log file at {log_path}: {error}"
            ) from error
        handlers.append(file_handler)

    root_logger = logging.getLogger()
    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)
        handler.close()
    root_logger.setLevel(level)
    for handler in handlers:
        handler.setFormatter(formatter)
        root_logger.addHandler(handler)

