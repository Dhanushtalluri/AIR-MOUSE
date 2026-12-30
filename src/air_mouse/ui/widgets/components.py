"""Small reusable PySide6 interface components."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLayout,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


class Panel(QFrame):
    """Rounded surface panel with an optional title and action widget."""

    def __init__(
        self,
        title: str = "",
        subtitle: str = "",
        action: QWidget | None = None,
        parent: QWidget | None = None,
    ) -> None:
        """Build a titled panel and expose its content layout."""
        super().__init__(parent)
        self.setObjectName("surface")
        self.content_layout = QVBoxLayout(self)
        self.content_layout.setContentsMargins(18, 17, 18, 18)
        self.content_layout.setSpacing(13)
        if title:
            header = QHBoxLayout()
            labels = QVBoxLayout()
            title_label = QLabel(title)
            title_label.setObjectName("sectionTitle")
            labels.addWidget(title_label)
            if subtitle:
                subtitle_label = QLabel(subtitle)
                subtitle_label.setObjectName("muted")
                labels.addWidget(subtitle_label)
            header.addLayout(labels)
            header.addStretch(1)
            if action is not None:
                header.addWidget(action)
            self.content_layout.addLayout(header)

    def add(self, widget: QWidget) -> None:
        """Append a widget to the panel content area."""
        self.content_layout.addWidget(widget)

    def add_layout(self, layout: QLayout) -> None:
        """Append a nested layout to the panel content area."""
        self.content_layout.addLayout(layout)


class MetricCard(QFrame):
    """Compact metric card with a large value and supporting note."""

    def __init__(
        self,
        label: str,
        value: str = "—",
        note: str = "",
        glyph: str = "◈",
        parent: QWidget | None = None,
    ) -> None:
        """Create a dashboard or performance metric card."""
        super().__init__(parent)
        self.setObjectName("metricCard")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(17, 16, 17, 16)
        layout.setSpacing(9)

        top = QHBoxLayout()
        self.label = QLabel(label)
        self.label.setObjectName("metricLabel")
        self.glyph = QLabel(glyph)
        self.glyph.setObjectName("brandMark")
        top.addWidget(self.label)
        top.addStretch(1)
        top.addWidget(self.glyph)
        layout.addLayout(top)

        self.value = QLabel(value)
        self.value.setObjectName("metricValue")
        layout.addWidget(self.value)
        self.note = QLabel(note)
        self.note.setObjectName("muted")
        self.note.setWordWrap(True)
        layout.addWidget(self.note)

    def set_value(self, value: str, note: str | None = None) -> None:
        """Update displayed metric content."""
        self.value.setText(value)
        if note is not None:
            self.note.setText(note)


class StatusPill(QLabel):
    """Compact inline status label."""

    def __init__(self, text: str, parent: QWidget | None = None) -> None:
        """Create a status pill with shared application styling."""
        super().__init__(text, parent)
        self.setObjectName("pill")
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)

    def set_status(self, text: str) -> None:
        """Update the status text."""
        self.setText(text)


class NoticeBanner(QFrame):
    """Inline notice for setup state, errors, or service availability."""

    def __init__(
        self,
        text: str,
        glyph: str = "ⓘ",
        parent: QWidget | None = None,
    ) -> None:
        """Create a notice banner with an icon and wrapping text."""
        super().__init__(parent)
        self.setObjectName("surfaceAlt")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(13, 10, 13, 10)
        layout.setSpacing(10)
        icon = QLabel(glyph)
        icon.setObjectName("brandMark")
        self.message = QLabel(text)
        self.message.setObjectName("muted")
        self.message.setWordWrap(True)
        layout.addWidget(icon, 0, Qt.AlignmentFlag.AlignTop)
        layout.addWidget(self.message, 1)

    def set_message(self, text: str) -> None:
        """Replace the notice text."""
        self.message.setText(text)


class PageHeader(QWidget):
    """Page title/subtitle row with an optional primary action."""

    def __init__(
        self,
        title: str,
        subtitle: str,
        action: QPushButton | None = None,
        parent: QWidget | None = None,
    ) -> None:
        """Create a consistent page heading."""
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        title_stack = QVBoxLayout()
        title_stack.setSpacing(4)
        title_label = QLabel(title)
        title_label.setObjectName("pageTitle")
        subtitle_label = QLabel(subtitle)
        subtitle_label.setObjectName("pageSubtitle")
        subtitle_label.setWordWrap(True)
        title_stack.addWidget(title_label)
        title_stack.addWidget(subtitle_label)
        layout.addLayout(title_stack, 1)
        if action is not None:
            layout.addWidget(action, 0, Qt.AlignmentFlag.AlignVCenter)
