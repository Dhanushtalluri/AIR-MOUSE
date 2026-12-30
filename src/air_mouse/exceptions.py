"""Application-specific exception types."""


class AirMouseError(Exception):
    """Base exception for errors raised by the application."""


class ConfigurationError(AirMouseError):
    """Raised when application configuration cannot be loaded or validated."""


class LoggingConfigurationError(AirMouseError):
    """Raised when logging cannot be configured from application settings."""


class CameraError(AirMouseError):
    """Base exception for camera discovery and capture errors."""


class CameraNotFoundError(CameraError):
    """Raised when no usable camera matches the requested selection."""


class CameraOpenError(CameraError):
    """Raised when a selected camera cannot be opened."""


class CameraReadError(CameraError):
    """Raised when a frame cannot be read after reconnect attempts."""


class HandTrackerError(AirMouseError):
    """Raised when the MediaPipe hand tracker cannot process a frame."""


class HandLandmarkerModelError(HandTrackerError):
    """Raised when the Hand Landmarker task model is missing or invalid."""


class CursorMappingError(AirMouseError):
    """Raised when monitor discovery or cursor mapping cannot be completed."""


class MonitorNotFoundError(CursorMappingError):
    """Raised when the configured monitor index is unavailable."""


class GestureEngineError(AirMouseError):
    """Base exception for gesture detection and dispatch errors."""


class GestureDetectionError(GestureEngineError):
    """Raised when a gesture detector returns invalid data or fails."""


class GestureExecutionError(GestureEngineError):
    """Raised when a gesture action cannot be executed."""


class MouseControllerError(AirMouseError):
    """Raised when the operating-system mouse controller operation fails."""

