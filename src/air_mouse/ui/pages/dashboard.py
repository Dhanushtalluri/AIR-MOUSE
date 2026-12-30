"""At-a-glance application overview page."""

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QLabel,
    QListWidget,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from air_mouse.ui.models import AppSnapshot
from air_mouse.ui.pages.base import BasePage
from air_mouse.ui.widgets.components import MetricCard, NoticeBanner, Panel


class DashboardPage(BasePage):
    """Show runtime status, connected components, and recent activity."""

    session_requested = Signal(bool)

    def __init__(self, parent: QWidget | None = None) -> None:
        """Build overview cards and service status panels."""
        super().__init__(
            "Dashboard",
            "Your gesture control workspace at a glance.",
            parent,
        )
        self.start_button = QPushButton("Start session")
        self.start_button.setObjectName("primaryButton")
        self.start_button.clicked.connect(self._toggle_session)
        self.header.layout().addWidget(self.start_button)

        self.notice = NoticeBanner(
            "The desktop interface is ready. Connect a runtime adapter to enable "
            "camera capture and gesture actions."
        )
        self.page_layout.addWidget(self.notice)

        metrics = QGridLayout()
        metrics.setSpacing(13)
        self.session_card = MetricCard("SESSION", "Ready", "Runtime status", "◉")
        self.camera_card = MetricCard("CAMERA", "Not connected", "Input source", "▣")
        self.gesture_card = MetricCard("GESTURES", "0 active", "Enabled controls", "✣")
        self.profile_card = MetricCard("PROFILE", "Default", "Current setup", "◇")
        for column, card in enumerate(
            (self.session_card, self.camera_card, self.gesture_card, self.profile_card)
        ):
            metrics.addWidget(card, 0, column)
        self.page_layout.addLayout(metrics)

        content = QGridLayout()
        content.setSpacing(15)
        preview_panel = Panel("Camera preview", "Live input appears here when connected")
        preview_canvas = QFramePlaceholder()
        preview_layout = QVBoxLayout(preview_canvas)
        preview_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview_view = QLabel("▣\n\nNo camera stream")
        self.preview_view.setObjectName("brandMark")
        self.preview_view.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview_view.setMinimumSize(320, 180)
        self.preview_view.setStyleSheet("font-size: 20px; color: #91a4bd;")
        self.preview_text = QLabel("Connect a camera to begin preview")
        self.preview_text.setObjectName("muted")
        preview_layout.addWidget(self.preview_view, 1)
        preview_layout.addWidget(self.preview_text)
        preview_layout.addStretch(1)
        preview_panel.add(preview_canvas)
        preview_action = QPushButton("Open camera preview")
        preview_action.clicked.connect(lambda: self.navigate_to.emit("camera"))
        preview_panel.add(preview_action)

        activity_panel = Panel("Recent activity", "Latest application events")
        self.activity_list = QListWidget()
        self.activity_list.setMinimumHeight(230)
        activity_panel.add(self.activity_list)
        view_logs = QPushButton("View all logs")
        view_logs.clicked.connect(lambda: self.navigate_to.emit("logs"))
        activity_panel.add(view_logs)
        content.addWidget(preview_panel, 0, 0)
        content.addWidget(activity_panel, 0, 1)
        content.setColumnStretch(0, 1)
        content.setColumnStretch(1, 1)
        self.page_layout.addLayout(content)
        self.page_layout.addStretch(1)
        self._preview_pixmap: QPixmap | None = None
        self._camera_warning: str | None = None

    def refresh(self, snapshot: AppSnapshot) -> None:
        """Update cards and recent activity from the service snapshot."""
        self.session_card.set_value(
            "Active" if snapshot.session_active else "Ready",
            snapshot.session_status,
        )
        self.camera_card.set_value(
            snapshot.camera_status,
            f"{snapshot.camera_device} · {snapshot.camera_resolution}",
        )
        enabled = sum(1 for gesture in snapshot.gestures.values() if gesture.enabled)
        self.gesture_card.set_value(f"{enabled} active", "Enabled gesture controls")
        self.profile_card.set_value(snapshot.active_profile, "Current setup")
        self.start_button.setText(
            "Stop session" if snapshot.session_active else "Start session"
        )
        self.activity_list.clear()
        for entry in snapshot.logs[:5]:
            self.activity_list.addItem(
                f"{entry.timestamp}   {entry.level:<7}   {entry.message}"
            )
        if snapshot.camera_status in {"Connected", "Image unavailable"}:
            if self._camera_warning:
                self.notice.set_message(self._camera_warning)
            elif snapshot.camera_status == "Image unavailable":
                self.notice.set_message(
                    "Camera opened but returned a black image. Check Camera Preview."
                )
            else:
                self.notice.set_message(
                    "Camera connected. Live hand tracking is running on this computer."
                )
            if self._preview_pixmap is None and not self._camera_warning:
                self.preview_text.setText("Waiting for camera frame…")
        else:
            self.notice.set_message(
                "Allow camera access to start live hand tracking and gesture control."
            )
            self.preview_text.setText("Connect a camera to begin preview")
            self._camera_warning = None
            self._preview_pixmap = None
            self.preview_view.setPixmap(QPixmap())
            self.preview_view.setText("▣\n\nNo camera stream")

    def set_frame(self, frame: object) -> None:
        """Display an RGB camera frame in the dashboard's live preview card."""
        try:
            height, width, _channels = frame.shape  # type: ignore[attr-defined]
            if int(frame[::32, ::32].max(initial=0)) <= 1:  # type: ignore[index]
                self._camera_warning = (
                    "Camera is connected but returning a black image. Check the "
                    "camera shutter, Windows privacy access, and lighting."
                )
                self.notice.set_message(self._camera_warning)
                self._preview_pixmap = None
                self.preview_view.setPixmap(QPixmap())
                self.preview_view.setText(
                    "Camera image is black\n\nCheck shutter and camera access"
                )
                self.preview_text.setText("No usable camera image")
                return
            self._camera_warning = None
            image = QImage(
                frame.data,
                width,
                height,
                frame.strides[0],  # type: ignore[attr-defined]
                QImage.Format.Format_RGB888,
            ).copy()
        except (AttributeError, TypeError, ValueError):
            self.preview_text.setText("Camera returned an invalid frame")
            return
        self._preview_pixmap = QPixmap.fromImage(image)
        self.preview_text.setText("Live camera preview")
        self._show_scaled_preview()

    def resizeEvent(self, event: object) -> None:  # noqa: N802 - Qt virtual method name
        """Keep the dashboard preview scaled as the responsive layout changes."""
        self._show_scaled_preview()
        super().resizeEvent(event)  # type: ignore[arg-type]

    def _show_scaled_preview(self) -> None:
        if self._preview_pixmap is None:
            return
        self.preview_view.setText("")
        self.preview_view.setPixmap(
            self._preview_pixmap.scaled(
                self.preview_view.size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )

    def _toggle_session(self) -> None:
        """Emit a lifecycle request without owning runtime behavior."""
        self.session_requested.emit(self.start_button.text() == "Start session")


class QFramePlaceholder(QFrame):
    """Reusable placeholder surface for an unavailable video stream."""

    def __init__(self, parent: QWidget | None = None) -> None:
        """Create a minimum-height preview surface."""
        super().__init__(parent)
        self.setObjectName("surfaceAlt")
        self.setMinimumHeight(245)
