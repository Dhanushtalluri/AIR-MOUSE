"""Runtime performance and diagnostics page."""

from PySide6.QtWidgets import QGridLayout, QLabel, QWidget

from air_mouse.ui.models import AppSnapshot
from air_mouse.ui.pages.base import BasePage
from air_mouse.ui.widgets.components import MetricCard, NoticeBanner, Panel


class PerformancePage(BasePage):
    """Show capture and processing metrics supplied by the runtime service."""

    def __init__(self, parent: QWidget | None = None) -> None:
        """Build monitoring cards and subsystem summary."""
        super().__init__(
            "Performance",
            "Monitor capture throughput, inference latency, and resource usage.",
            parent,
        )
        self.notice = NoticeBanner(
            "Performance metrics become available when a camera and inference "
            "runtime adapter is connected. No sample values are shown."
        )
        self.page_layout.addWidget(self.notice)

        grid = QGridLayout()
        grid.setSpacing(13)
        self.fps_card = MetricCard("CAMERA FPS", "—", "Frames per second", "▣")
        self.latency_card = MetricCard("INFERENCE LATENCY", "—", "Per-frame model time", "◷")
        self.cpu_card = MetricCard("CPU USAGE", "—", "Application process", "▥")
        self.memory_card = MetricCard("MEMORY", "—", "Application process", "▤")
        for column, card in enumerate(
            (self.fps_card, self.latency_card, self.cpu_card, self.memory_card)
        ):
            grid.addWidget(card, 0, column)
        self.page_layout.addLayout(grid)

        system_panel = Panel("Subsystem health", "Live availability from the application service")
        self.health_labels: dict[str, QLabel] = {}
        for name in ("Camera capture", "Hand Landmarker", "Gesture engine", "Mouse control"):
            row = QGridLayout()
            label = QLabel(name)
            status = QLabel("Not connected")
            status.setObjectName("muted")
            row.addWidget(label, 0, 0)
            row.addWidget(status, 0, 1)
            row.setColumnStretch(0, 1)
            system_panel.add_layout(row)
            self.health_labels[name] = status
        self.page_layout.addWidget(system_panel)

        diagnostics = Panel("Runtime detail", "Values supplied by active subsystem adapters")
        self.diagnostic_text = QLabel(
            "The UI is separated from runtime services. Connect service adapters to "
            "populate these diagnostics."
        )
        self.diagnostic_text.setObjectName("muted")
        self.diagnostic_text.setWordWrap(True)
        diagnostics.add(self.diagnostic_text)
        self.page_layout.addWidget(diagnostics)
        self.page_layout.addStretch(1)

    def refresh(self, snapshot: AppSnapshot) -> None:
        """Display measurements when supplied by the service snapshot."""
        self.fps_card.set_value(
            f"{snapshot.camera_fps:.1f}" if snapshot.camera_fps is not None else "—",
            "Frames per second" if snapshot.camera_fps is not None else "No camera data",
        )
        self.latency_card.set_value(
            f"{snapshot.inference_ms:.1f} ms"
            if snapshot.inference_ms is not None
            else "—",
            "Per-frame model time",
        )
        self.cpu_card.set_value(
            f"{snapshot.cpu_percent:.0f}%"
            if snapshot.cpu_percent is not None
            else "—",
            "Application process",
        )
        self.memory_card.set_value(
            f"{snapshot.memory_mb:.0f} MB"
            if snapshot.memory_mb is not None
            else "—",
            "Application process",
        )
        camera_ready = snapshot.camera_status == "Connected"
        self.health_labels["Camera capture"].setText(
            "Connected" if camera_ready else "Not connected"
        )
        self.health_labels["Hand Landmarker"].setText(
            "Active" if snapshot.session_active else "Not connected"
        )
        self.health_labels["Gesture engine"].setText(
            "Active" if snapshot.session_active else "Not connected"
        )
        self.health_labels["Mouse control"].setText("Available" if snapshot.session_active else "Ready")
