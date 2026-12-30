"""Application shell with responsive navigation and stacked feature pages."""

from PySide6.QtCore import Signal
from PySide6.QtGui import QResizeEvent
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QStatusBar,
    QVBoxLayout,
    QWidget,
)

from air_mouse.ui.models import AppSnapshot
from air_mouse.ui.pages import (
    CameraPreviewPage,
    DashboardPage,
    GestureManagerPage,
    LogsPage,
    PerformancePage,
    ProfilesPage,
    SettingsPage,
)
from air_mouse.ui.widgets import LiveOverlay

NAV_ITEMS = (
    ("dashboard", "⌂", "Dashboard"),
    ("camera", "▣", "Camera Preview"),
    ("settings", "⚙", "Settings"),
    ("profiles", "◇", "Profiles"),
    ("performance", "▥", "Performance"),
    ("gestures", "✣", "Gesture Manager"),
    ("logs", "≡", "Logs"),
)


class MainWindow(QMainWindow):
    """Root window containing navigation, page stack, and global actions."""

    theme_requested = Signal(str)

    def __init__(self, theme: str = "dark") -> None:
        """Build the app shell and instantiate all view pages."""
        super().__init__()
        self.setWindowTitle("AI Gesture Mouse")
        self.setMinimumSize(800, 620)
        self.resize(1440, 920)
        self._theme = theme
        self._compact = False
        self._nav_buttons: dict[str, QPushButton] = {}
        self.live_overlay = LiveOverlay(self)

        root = QWidget()
        root_layout = QHBoxLayout(root)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)
        self.sidebar = self._build_sidebar()
        root_layout.addWidget(self.sidebar)

        main_area = QWidget()
        main_layout = QVBoxLayout(main_area)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        self.topbar = self._build_topbar()
        main_layout.addWidget(self.topbar)

        self.stack = QStackedWidget()
        self.pages: dict[str, QWidget] = {
            "dashboard": DashboardPage(),
            "camera": CameraPreviewPage(),
            "settings": SettingsPage(),
            "profiles": ProfilesPage(),
            "performance": PerformancePage(),
            "gestures": GestureManagerPage(),
            "logs": LogsPage(),
        }
        self._page_order: list[str] = []
        for page_id, _icon, _label in NAV_ITEMS:
            page = self.pages[page_id]
            if hasattr(page, "navigate_to"):
                page.navigate_to.connect(self.navigate)
            self.stack.addWidget(page)
            self._page_order.append(page_id)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidget(self.stack)
        main_layout.addWidget(scroll, 1)
        root_layout.addWidget(main_area, 1)
        self.setCentralWidget(root)

        self.setStatusBar(QStatusBar())
        self.statusBar().showMessage("Desktop interface ready · Runtime adapter not connected")
        self.navigate("dashboard")

    def _build_sidebar(self) -> QFrame:
        """Construct the fixed-width primary navigation rail."""
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(242)
        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(17, 19, 17, 18)
        layout.setSpacing(7)

        brand = QHBoxLayout()
        mark = QLabel("◉")
        mark.setObjectName("brandMark")
        title_stack = QVBoxLayout()
        title_stack.setSpacing(1)
        title = QLabel("Gesture Mouse")
        title.setObjectName("brandTitle")
        subtitle = QLabel("CONTROL DESK")
        subtitle.setObjectName("muted")
        subtitle.setStyleSheet("font-size: 9px; letter-spacing: 1.2px;")
        title_stack.addWidget(title)
        title_stack.addWidget(subtitle)
        brand.addWidget(mark)
        brand.addSpacing(6)
        brand.addLayout(title_stack)
        brand.addStretch(1)
        layout.addLayout(brand)
        layout.addSpacing(27)

        nav_caption = QLabel("WORKSPACE")
        nav_caption.setObjectName("muted")
        nav_caption.setStyleSheet("font-size: 10px; font-weight: 700; letter-spacing: 1px;")
        layout.addWidget(nav_caption)

        self._button_group = QButtonGroup(sidebar)
        self._button_group.setExclusive(True)
        for page_id, icon, label in NAV_ITEMS:
            button = QPushButton(f"{icon}   {label}")
            button.setObjectName("navButton")
            button.setCheckable(True)
            button.setMinimumHeight(42)
            button.clicked.connect(lambda _checked=False, key=page_id: self.navigate(key))
            self._button_group.addButton(button)
            self._nav_buttons[page_id] = button
            layout.addWidget(button)

        layout.addStretch(1)
        status_card = QFrame()
        status_card.setObjectName("surfaceAlt")
        status_layout = QVBoxLayout(status_card)
        status_layout.setContentsMargins(12, 11, 12, 11)
        service_label = QLabel("RUNTIME STATUS")
        service_label.setObjectName("muted")
        service_label.setStyleSheet("font-size: 10px; font-weight: 700;")
        self.sidebar_status = QLabel("●  Not connected")
        self.sidebar_status.setObjectName("muted")
        status_layout.addWidget(service_label)
        status_layout.addWidget(self.sidebar_status)
        layout.addWidget(status_card)

        footer = QLabel("AI Gesture Mouse  ·  v0.1.0")
        footer.setObjectName("muted")
        footer.setStyleSheet("font-size: 10px; padding-top: 10px;")
        layout.addWidget(footer)
        return sidebar

    def _build_topbar(self) -> QFrame:
        """Construct global page context and theme controls."""
        topbar = QFrame()
        topbar.setObjectName("topbar")
        layout = QHBoxLayout(topbar)
        layout.setContentsMargins(25, 13, 25, 13)
        self.page_context = QLabel("Overview")
        self.page_context.setObjectName("muted")
        layout.addWidget(self.page_context)
        layout.addStretch(1)
        self.runtime_pill = QLabel("●  Runtime offline")
        self.runtime_pill.setObjectName("pill")
        layout.addWidget(self.runtime_pill)
        self.theme_button = QPushButton()
        self.theme_button.clicked.connect(self._toggle_theme)
        layout.addWidget(self.theme_button)
        self._set_theme_button()
        return topbar

    def navigate(self, page_id: str) -> None:
        """Select a page by stable navigation identifier."""
        if page_id not in self.pages:
            return
        self.stack.setCurrentWidget(self.pages[page_id])
        self._nav_buttons[page_id].setChecked(True)
        self.page_context.setText(dict((key, label) for key, _icon, label in NAV_ITEMS)[page_id])

    def update_snapshot(self, snapshot: AppSnapshot) -> None:
        """Forward current service state to all page view models."""
        self.live_overlay.update_snapshot(snapshot)
        for page in self.pages.values():
            refresh = getattr(page, "refresh", None)
            if refresh is not None:
                refresh(snapshot)
        connected = snapshot.session_active
        self.sidebar_status.setText(
            "●  Gesture runtime active"
            if connected
            else "●  Connecting"
            if snapshot.camera_status == "Connecting"
            else "●  Not connected"
        )
        self.runtime_pill.setText(
            "●  Runtime active" if connected else "●  Runtime offline"
        )
        self.statusBar().showMessage(
            f"{snapshot.session_status} · Profile: {snapshot.active_profile}"
        )

    def set_theme(self, theme: str) -> None:
        """Update shell theme state and theme toggle label."""
        self._theme = theme
        self._set_theme_button()

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802 - Qt virtual method name
        """Collapse the sidebar labels when the window becomes narrow."""
        compact = self.width() < 1050
        if compact != self._compact:
            self._compact = compact
            self.sidebar.setFixedWidth(76 if compact else 242)
            for page_id, icon, label in NAV_ITEMS:
                self._nav_buttons[page_id].setText(icon if compact else f"{icon}   {label}")
                self._nav_buttons[page_id].setToolTip(label if compact else "")
        super().resizeEvent(event)

    def _toggle_theme(self) -> None:
        """Request the opposite theme from the theme manager."""
        self.theme_requested.emit("light" if self._theme == "dark" else "dark")

    def _set_theme_button(self) -> None:
        """Set the theme toggle label to the alternate mode."""
        self.theme_button.setText("☀ Light" if self._theme == "dark" else "☾ Dark")
