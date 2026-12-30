"""Searchable application log viewer."""

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QFileDialog,
    QComboBox,
    QHBoxLayout,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QWidget,
)

from air_mouse.ui.models import AppSnapshot
from air_mouse.ui.pages.base import BasePage
from air_mouse.ui.widgets.components import Panel


class LogsPage(BasePage):
    """View, filter, clear, and export in-app log records."""

    clear_requested = Signal()
    export_requested = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        """Build log filters and a read-only log display."""
        super().__init__(
            "Logs",
            "Review runtime events, warnings, and application activity.",
            parent,
        )
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search logs…")
        self.search.textChanged.connect(self._render_logs)
        self.level_filter = QComboBox()
        self.level_filter.addItems(["All levels", "INFO", "WARNING", "ERROR", "DEBUG"])
        self.level_filter.currentIndexChanged.connect(self._render_logs)
        toolbar = QHBoxLayout()
        toolbar.addWidget(self.search, 1)
        toolbar.addWidget(self.level_filter)
        clear_button = QPushButton("Clear logs")
        clear_button.clicked.connect(self.clear_requested.emit)
        export_button = QPushButton("Export")
        export_button.clicked.connect(self._export)
        toolbar.addWidget(export_button)
        toolbar.addWidget(clear_button)
        self.page_layout.addLayout(toolbar)

        panel = Panel("Application activity", "Newest events appear at the top")
        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        self.output.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        panel.add(self.output)
        self.page_layout.addWidget(panel, 1)
        self._entries = ()

    def refresh(self, snapshot: AppSnapshot) -> None:
        """Replace the backing list and apply current filters."""
        self._entries = snapshot.logs
        self._render_logs()

    def _render_logs(self, *_: object) -> None:
        """Render entries matching the search and level filters."""
        query = self.search.text().casefold()
        selected_level = self.level_filter.currentText()
        rows = []
        for entry in self._entries:
            if selected_level != "All levels" and entry.level != selected_level:
                continue
            message = f"{entry.timestamp}  {entry.level:<7}  {entry.source:<18}  {entry.message}"
            if query and query not in message.casefold():
                continue
            rows.append(message)
        self.output.setPlainText("\n".join(rows))

    def _export(self) -> None:
        """Ask for a destination and forward it to the controller."""
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Export logs",
            "air_mouse_logs.jsonl",
            "JSON Lines (*.jsonl);;All files (*)",
        )
        if path:
            self.export_requested.emit(path)
