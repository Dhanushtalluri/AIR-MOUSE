"""Shared layout base for scrollable application pages."""

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QVBoxLayout, QWidget

from air_mouse.ui.widgets.components import PageHeader


class BasePage(QWidget):
    """Page scaffold with a title row and consistent vertical spacing."""

    navigate_to = Signal(str)

    def __init__(
        self,
        title: str,
        subtitle: str,
        parent: QWidget | None = None,
    ) -> None:
        """Initialize the page content layout and heading."""
        super().__init__(parent)
        self.page_layout = QVBoxLayout(self)
        self.page_layout.setContentsMargins(26, 23, 26, 28)
        self.page_layout.setSpacing(19)
        self.header = PageHeader(title, subtitle)
        self.page_layout.addWidget(self.header)

    def add_content(self, widget: QWidget) -> None:
        """Add a content widget below the page header."""
        self.page_layout.addWidget(widget)
