"""Always-on-top telemetry overlay for live gesture-mouse runtime metrics."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QShowEvent
from PySide6.QtWidgets import QApplication, QFrame, QGridLayout, QHBoxLayout
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from air_mouse.ui.models import AppSnapshot


class LiveOverlay(QWidget):
    """Show runtime telemetry in a non-interactive floating panel.

    Values come from an application service through :class:`AppSnapshot`. Missing
    measurements are displayed as unavailable rather than being estimated.
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        """Create a frameless top-level overlay with a two-column metric grid."""
        flags = (
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowDoesNotAcceptFocus
            | Qt.WindowType.WindowTransparentForInput
        )
        super().__init__(parent, flags)
        self.setObjectName("liveOverlayWindow")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setWindowTitle("AI Gesture Mouse — Live Overlay")
        self.setFixedWidth(330)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        card = QFrame()
        card.setObjectName("liveOverlay")
        content = QVBoxLayout(card)
        content.setContentsMargins(16, 14, 16, 16)
        content.setSpacing(12)

        header = QHBoxLayout()
        title = QLabel("LIVE TELEMETRY")
        title.setObjectName("overlayTitle")
        self.runtime_state = QLabel("●  STANDBY")
        self.runtime_state.setObjectName("overlayState")
        header.addWidget(title)
        header.addStretch(1)
        header.addWidget(self.runtime_state)
        content.addLayout(header)

        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(9)
        self._values: dict[str, QLabel] = {}
        metrics = (
            ("fps", "FPS"),
            ("latency", "LATENCY"),
            ("gesture", "GESTURE"),
            ("confidence", "CONFIDENCE"),
            ("cpu", "CPU USAGE"),
            ("memory", "MEMORY"),
            ("tracking", "TRACKING CONF."),
            ("resolution", "CAMERA SIZE"),
        )
        for index, (key, label_text) in enumerate(metrics):
            row, column = divmod(index, 2)
            cell = QFrame()
            cell.setObjectName("overlayMetric")
            cell_layout = QVBoxLayout(cell)
            cell_layout.setContentsMargins(10, 8, 10, 8)
            cell_layout.setSpacing(4)
            label = QLabel(label_text)
            label.setObjectName("overlayMetricLabel")
            value = QLabel("—")
            value.setObjectName("overlayMetricValue")
            value.setMinimumWidth(112)
            cell_layout.addWidget(label)
            cell_layout.addWidget(value)
            grid.addWidget(cell, row, column)
            self._values[key] = value
        content.addLayout(grid)
        root.addWidget(card)
        self.hide()

    def update_snapshot(self, snapshot: AppSnapshot) -> None:
        """Refresh displayed measurements from the latest immutable snapshot."""
        self._values["fps"].setText(
            f"{snapshot.camera_fps:.1f} fps"
            if snapshot.camera_fps is not None
            else "—"
        )
        self._values["latency"].setText(
            f"{snapshot.inference_ms:.1f} ms"
            if snapshot.inference_ms is not None
            else "—"
        )
        self._values["gesture"].setText(snapshot.current_gesture or "None")
        self._values["confidence"].setText(
            self._format_percent(snapshot.gesture_confidence)
        )
        self._values["cpu"].setText(
            self._format_percent(snapshot.cpu_percent, normalized=False)
        )
        self._values["memory"].setText(
            f"{snapshot.memory_mb:.0f} MB"
            if snapshot.memory_mb is not None
            else "—"
        )
        self._values["tracking"].setText(
            self._format_percent(snapshot.tracking_confidence)
        )
        self._values["resolution"].setText(snapshot.camera_resolution)
        self.runtime_state.setText(
            "●  ACTIVE" if snapshot.session_active else "●  STANDBY"
        )
        overlay = snapshot.settings.get("ui", {}).get("overlay", {})
        self._set_metric_visible("fps", bool(overlay.get("show_fps", True)))
        self.set_overlay_enabled(bool(overlay.get("enabled", True)))

    def set_overlay_enabled(self, enabled: bool) -> None:
        """Show or hide the floating panel without changing application focus."""
        if enabled:
            if not self.isVisible():
                self.show()
        else:
            self.hide()

    def _set_metric_visible(self, key: str, visible: bool) -> None:
        """Show or hide one metric cell by its stable identifier."""
        cell = self._values[key].parentWidget()
        if cell is not None:
            cell.setVisible(visible)

    @staticmethod
    def _format_percent(value: float | None, *, normalized: bool = True) -> str:
        """Format normalized confidence or percentage-valued metrics."""
        if value is None:
            return "—"
        percent = value * 100.0 if normalized else value
        return f"{percent:.0f}%"

    def _reposition(self) -> None:
        """Anchor the panel to the top-right corner of the current display."""
        screen = self.screen() or QApplication.primaryScreen()
        if screen is None:
            return
        bounds = screen.availableGeometry()
        margin = 18
        self.move(
            bounds.right() - self.width() - margin + 1,
            bounds.top() + margin,
        )

    def showEvent(self, event: QShowEvent) -> None:  # noqa: N802 - Qt virtual method
        """Reposition the overlay when it becomes visible."""
        self._reposition()
        super().showEvent(event)
