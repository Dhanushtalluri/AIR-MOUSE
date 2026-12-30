"""Camera selection and preview page."""

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from air_mouse.ui.models import AppSnapshot
from air_mouse.ui.pages.base import BasePage
from air_mouse.ui.widgets.components import NoticeBanner, Panel, StatusPill


class CameraPreviewPage(BasePage):
    """Present camera controls and a clean preview surface."""

    camera_requested = Signal(bool)
    configuration_changed = Signal(str, str)
    refresh_devices_requested = Signal()
    camera_settings_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        """Build camera selection, status, and preview panels."""
        super().__init__(
            "Camera preview",
            "Choose an input device and inspect the live hand-tracking feed.",
            parent,
        )
        self.connection_button = QPushButton("Connect camera")
        self.connection_button.setObjectName("primaryButton")
        self.connection_button.clicked.connect(self._toggle_camera)
        self.header.layout().addWidget(self.connection_button)

        controls = Panel("Input source", "Camera selection and capture format")
        row = QHBoxLayout()
        device_block = QVBoxLayout()
        device_block.addWidget(self._field_label("Camera device"))
        self.device_combo = QComboBox()
        self.device_combo.addItems(["Auto detect"])
        device_block.addWidget(self.device_combo)
        resolution_block = QVBoxLayout()
        resolution_block.addWidget(self._field_label("Resolution"))
        self.resolution_combo = QComboBox()
        self.resolution_combo.addItems(["720p", "1080p"])
        resolution_block.addWidget(self.resolution_combo)
        row.addLayout(device_block, 2)
        row.addLayout(resolution_block, 1)
        controls.add_layout(row)
        self.scan_button = QPushButton("Refresh cameras")
        self.scan_button.clicked.connect(self.refresh_devices_requested)
        controls.add(self.scan_button)
        self.apply_button = QPushButton("Apply selection")
        self.apply_button.clicked.connect(self._apply_configuration)
        controls.add(self.apply_button)
        self.open_settings_button = QPushButton("Open Windows camera privacy settings")
        self.open_settings_button.clicked.connect(self.camera_settings_requested)
        self.open_settings_button.hide()
        controls.add(self.open_settings_button)
        self.page_layout.addWidget(controls)

        self.notice = NoticeBanner("Select a camera and connect to start live preview.")
        self.page_layout.addWidget(self.notice)
        self._camera_warning: str | None = None
        self._black_frame_active = False

        preview = Panel("Live preview", "RGB feed with optional hand landmark overlay")
        self.preview_surface = QFrame()
        self.preview_surface.setObjectName("surfaceAlt")
        self.preview_surface.setMinimumHeight(390)
        preview_layout = QVBoxLayout(self.preview_surface)
        preview_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.frame_view = QLabel("▣\n\nNo camera stream")
        self.frame_view.setObjectName("brandMark")
        self.frame_view.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.frame_view.setMinimumSize(320, 240)
        self.frame_view.setStyleSheet("font-size: 24px; color: #91a4bd;")
        self.preview_title = QLabel("Waiting for camera service")
        self.preview_title.setObjectName("sectionTitle")
        self.preview_hint = QLabel("No video frames are currently available")
        self.preview_hint.setObjectName("muted")
        preview_layout.addWidget(self.frame_view, 1)
        preview_layout.addWidget(self.preview_title)
        preview_layout.addWidget(self.preview_hint)
        preview.add(self.preview_surface)

        footer = QHBoxLayout()
        self.status_pill = StatusPill("Not connected")
        self.frame_rate = QLabel("FPS  —")
        self.frame_rate.setObjectName("muted")
        self.hand_count = QLabel("Hands  0")
        self.hand_count.setObjectName("muted")
        footer.addWidget(self.status_pill)
        footer.addStretch(1)
        footer.addWidget(self.frame_rate)
        footer.addSpacing(18)
        footer.addWidget(self.hand_count)
        preview.add_layout(footer)
        self.page_layout.addWidget(preview, 1)


    def refresh(self, snapshot: AppSnapshot) -> None:
        """Reflect current source and capture metrics in the preview controls."""
        self._set_combo_value(self.device_combo, snapshot.camera_device)
        self._set_combo_value(self.resolution_combo, snapshot.camera_resolution)
        self.status_pill.set_status(snapshot.camera_status)
        self.frame_rate.setText(
            f"FPS  {snapshot.camera_fps:.1f}"
            if snapshot.camera_fps is not None
            else "FPS  —"
        )
        self.hand_count.setText(f"Hands  {snapshot.detected_hands}")
        image_unavailable = snapshot.camera_status == "Image unavailable"
        self.preview_title.setText(
            "Camera opened; no visible image"
            if self._black_frame_active or image_unavailable
            else "Camera connected"
            if snapshot.camera_status == "Connected"
            else snapshot.camera_status
        )
        if self._black_frame_active or image_unavailable:
            self.preview_hint.setText(
                "Open the shutter, check Windows camera access, and add light"
            )
            self.preview_hint.show()
        elif snapshot.camera_status == "Connected":
            self.preview_hint.setText("Waiting for the first camera frame…")
        else:
            self._black_frame_active = False
            self.preview_hint.setText("No video frames are currently available")
            self.preview_hint.show()
            self.frame_view.clear()
            self.frame_view.setText("▣\n\nNo camera stream")
            self._frame_pixmap = None
        self.connection_button.setText(
            "Disconnect camera"
            if snapshot.camera_status in {"Connected", "Connecting", "Image unavailable"}
            else "Connect camera"
        )
        if self._camera_warning:
            self.notice.set_message(self._camera_warning)
        else:
            self.notice.set_message(
                "Live camera connected. Frames are shown in RGB format."
                if snapshot.camera_status == "Connected"
                else "Choose a camera, refresh the device list, then connect."
            )

    def set_available_cameras(self, indexes: list[int]) -> None:
        """Replace device choices with the indexes detected by OpenCV."""
        selected = self.device_combo.currentText()
        self.device_combo.blockSignals(True)
        self.device_combo.clear()
        self.device_combo.addItem("Auto detect")
        for index in indexes:
            self.device_combo.addItem(f"{index}")
        self.device_combo.setCurrentText(selected if selected in ["Auto detect", *(str(i) for i in indexes)] else "Auto detect")
        self.device_combo.blockSignals(False)
        if indexes:
            self.notice.set_message(f"Found {len(indexes)} camera device(s). Select one and connect.")
            self.open_settings_button.hide()
        else:
            self.notice.set_message(
                "No camera detected. Check Windows Camera access and desktop-app access, "
                "close other camera apps, then refresh."
            )
            self.open_settings_button.show()

    def set_camera_warning(self, message: str, *, show_settings: bool = False) -> None:
        """Show an actionable camera or tracking warning in the preview page."""
        self._camera_warning = message
        self.notice.set_message(message)
        self.open_settings_button.setVisible(show_settings)

    def clear_camera_warning(self) -> None:
        """Remove the camera warning after a valid image is received."""
        self._camera_warning = None
        self.open_settings_button.hide()

    def set_frame(self, frame: object) -> None:
        """Display a NumPy RGB frame while owning a safe copy of its memory."""
        try:
            height, width, channels = frame.shape  # type: ignore[attr-defined]
            if int(frame[::32, ::32].max(initial=0)) <= 1:  # type: ignore[index]
                self._black_frame_active = True
                self._frame_pixmap = None
                self.frame_view.setPixmap(QPixmap())
                self.frame_view.setText("Camera image is black")
                self.preview_title.setText("Camera opened; no visible image")
                self.preview_hint.setText(
                    "Open the shutter, check Windows camera access, and add light"
                )
                self.preview_hint.show()
                if self._camera_warning is None:
                    self.set_camera_warning(
                        "Camera opened but the image is black. Check the camera "
                        "shutter, Windows desktop-app access, and lighting.",
                        show_settings=True,
                    )
                return
            self._black_frame_active = False
            self.clear_camera_warning()
            image = QImage(
                frame.data, width, height, frame.strides[0], QImage.Format.Format_RGB888  # type: ignore[attr-defined]
            ).copy()
            self._frame_pixmap = QPixmap.fromImage(image)
            self.preview_hint.hide()
            self._show_scaled_frame()
        except (AttributeError, TypeError, ValueError):
            self.preview_title.setText("Received an invalid camera frame")

    def _show_scaled_frame(self) -> None:
        pixmap = getattr(self, "_frame_pixmap", None)
        if pixmap is not None:
            self.frame_view.setPixmap(pixmap.scaled(
                self.frame_view.size(), Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            ))

    def resizeEvent(self, event: object) -> None:  # noqa: N802 - Qt virtual method name
        self._show_scaled_frame()
        super().resizeEvent(event)  # type: ignore[arg-type]

    def _toggle_camera(self) -> None:
        """Send a capture lifecycle request through the controller."""
        self.camera_requested.emit(self.connection_button.text() == "Connect camera")

    def _emit_configuration(self, *_: object) -> None:
        """Emit selected device and capture resolution."""
        self.configuration_changed.emit(
            self.device_combo.currentText(),
            self.resolution_combo.currentText(),
        )

    def _apply_configuration(self) -> None:
        """Apply the chosen camera only after the user presses Apply."""
        self._emit_configuration()

    @staticmethod
    def _field_label(text: str) -> QLabel:
        """Create a muted compact field caption."""
        label = QLabel(text)
        label.setObjectName("muted")
        return label

    @staticmethod
    def _set_combo_value(combo: QComboBox, value: str) -> None:
        """Select a value or append it if loaded settings contain a custom value."""
        index = combo.findText(value)
        if index < 0:
            combo.addItem(value)
            index = combo.count() - 1
        combo.setCurrentIndex(index)
