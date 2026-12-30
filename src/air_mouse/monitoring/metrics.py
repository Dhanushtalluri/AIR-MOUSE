"""Cross-platform process CPU and resident-memory sampling."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ProcessMetrics:
    """A process resource sample; memory is reported in mebibytes."""

    cpu_percent: float | None
    memory_mb: float | None


class ProcessMetricsProvider:
    """Read this process's CPU utilization and resident memory using psutil."""

    def __init__(self) -> None:
        """Initialize a non-blocking CPU sampler when psutil is available."""
        try:
            import psutil

            self._process = psutil.Process()
            self._process.cpu_percent(interval=None)
        except (ImportError, OSError):
            self._process = None

    def sample(self) -> ProcessMetrics:
        """Return the latest CPU percentage and resident memory sample."""
        if self._process is None:
            return ProcessMetrics(None, None)
        try:
            cpu_percent = float(self._process.cpu_percent(interval=None))
            memory_mb = float(self._process.memory_info().rss) / (1024 * 1024)
        except (OSError, self._process_error_type()):
            return ProcessMetrics(None, None)
        return ProcessMetrics(cpu_percent, memory_mb)

    def _process_error_type(self) -> type[Exception]:
        """Get psutil's base error type without making it a hard import."""
        try:
            import psutil
        except ImportError:
            return OSError
        return psutil.Error
