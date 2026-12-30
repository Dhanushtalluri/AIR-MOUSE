"""Application settings page with camera, cursor, filter, and appearance controls."""

from PySide6.QtCore import QTimer, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from air_mouse.config import load_settings
from air_mouse.ui.models import AppSnapshot
from air_mouse.ui.pages.base import BasePage
from air_mouse.ui.widgets.components import NoticeBanner, Panel


class SettingsPage(BasePage):
    """Collect user-editable preferences and emit values to the service layer."""

    settings_saved = Signal(dict)
    theme_selected = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        """Create categorized settings forms with validated numeric controls."""
        super().__init__(
            "Settings",
            "Tune camera input, cursor behavior, smoothing, and appearance.",
            parent,
        )
        self._loaded = False
        self._loading = False
        self._dirty = False
        self._build_camera_panel()
        self._build_cursor_panel()
        self._build_appearance_panel()
        self._build_gesture_threshold_panel()

        actions = QHBoxLayout()
        actions.addStretch(1)
        reset_button = QPushButton("Reset to defaults")
        reset_button.clicked.connect(self._reset_defaults)
        save_button = QPushButton("Save changes")
        save_button.setObjectName("primaryButton")
        save_button.clicked.connect(self._save)
        actions.addWidget(reset_button)
        actions.addWidget(save_button)
        self.page_layout.addLayout(actions)
        self.page_layout.addStretch(1)
        self._autosave = QTimer(self)
        self._autosave.setSingleShot(True)
        self._autosave.setInterval(450)
        self._autosave.timeout.connect(self._save)
        self._connect_autosave()

    def _build_camera_panel(self) -> None:
        """Add camera input and hand-tracking model settings."""
        panel = Panel("Camera & tracking", "Capture format and model configuration")
        form = QFormLayout()
        self.resolution = QComboBox()
        self.resolution.addItems(["720p", "1080p"])
        self.target_fps = QSpinBox()
        self.target_fps.setRange(1, 120)
        self.target_fps.setSuffix(" fps")
        self.device_index = QComboBox()
        self.device_index.addItems(["Auto detect", "0", "1", "2", "3"])
        self.model_path = QLineEdit("models/hand_landmarker.task")
        self.model_path.setPlaceholderText("Path to hand_landmarker.task")
        form.addRow("Resolution", self.resolution)
        form.addRow("Target frame rate", self.target_fps)
        form.addRow("Camera device", self.device_index)
        form.addRow("Hand Landmarker model", self.model_path)
        panel.add_layout(form)
        panel.add(
            NoticeBanner(
                "The model path is displayed here; model downloads are managed "
                "outside the desktop UI."
            )
        )
        self.page_layout.addWidget(panel)

    def _build_cursor_panel(self) -> None:
        """Add monitor mapping and smoothing controls."""
        panel = Panel("Cursor control", "Movement range, responsiveness, and filtering")
        form = QFormLayout()
        self.sensitivity = self._double_spin(0.1, 8.0, 0.1, 1.0)
        self.mouse_speed = self._double_spin(0.1, 8.0, 0.1, 1.0)
        self.dead_zone = self._double_spin(0.0, 0.2, 0.001, 0.003, 3)
        self.edge_padding = self._double_spin(0.0, 0.2, 0.01, 0.03)
        self.acceleration = self._double_spin(0.0, 10.0, 0.1, 2.0)
        self.max_step = QSpinBox()
        self.max_step.setRange(1, 1000)
        self.max_step.setSuffix(" px / frame")
        self.monitor_index = QSpinBox()
        self.monitor_index.setRange(0, 16)
        form.addRow("Monitor index", self.monitor_index)
        form.addRow("Sensitivity", self.sensitivity)
        form.addRow("Mouse speed", self.mouse_speed)
        form.addRow("Dead zone", self.dead_zone)
        form.addRow("Edge padding", self.edge_padding)
        form.addRow("Acceleration", self.acceleration)
        form.addRow("Maximum cursor step", self.max_step)

        self.filter_name = QComboBox()
        self.filter_name.addItem("One Euro", "one_euro")
        self.filter_name.addItem("Moving average", "moving_average")
        self.filter_name.addItem("Exponential moving average", "ema")
        self.filter_name.addItem("Kalman", "kalman")
        self.filter_name.addItem("Disabled", "none")
        form.addRow("Smoothing filter", self.filter_name)
        self.filter_window = QSpinBox()
        self.filter_window.setRange(1, 30)
        form.addRow("Moving average window", self.filter_window)
        self.ema_alpha = self._double_spin(0.01, 1.0, 0.01, 0.4, 2)
        form.addRow("EMA alpha", self.ema_alpha)
        self.one_euro_min_cutoff = self._double_spin(0.01, 20.0, 0.1, 1.0)
        self.one_euro_beta = self._double_spin(0.0, 5.0, 0.001, 0.007, 3)
        form.addRow("One Euro minimum cutoff", self.one_euro_min_cutoff)
        form.addRow("One Euro beta", self.one_euro_beta)
        panel.add_layout(form)
        self.page_layout.addWidget(panel)

    def _build_appearance_panel(self) -> None:
        """Add dark/light theme selection."""
        panel = Panel("Appearance", "Personalize the desktop interface")
        form = QFormLayout()
        self.theme = QComboBox()
        self.theme.addItem("Dark", "dark")
        self.theme.addItem("Light", "light")
        self.theme.currentIndexChanged.connect(self._theme_changed)
        form.addRow("Color theme", self.theme)
        self.overlay_enabled = QCheckBox("Show camera overlay")
        self.show_landmarks = QCheckBox("Draw hand landmarks")
        self.show_fps = QCheckBox("Show camera FPS")
        form.addRow("Overlay", self.overlay_enabled)
        form.addRow("Landmarks", self.show_landmarks)
        form.addRow("Performance", self.show_fps)
        panel.add_layout(form)
        self.page_layout.addWidget(panel)

    def _build_gesture_threshold_panel(self) -> None:
        """Create editable controls for normalized gesture detector thresholds."""
        panel = Panel(
            "Gesture detection thresholds",
            "Distances are normalized to hand size; angles are in degrees.",
        )
        form = QFormLayout()
        ranges = {
            "pinch_threshold": (0.01, 2.0, 0.01),
            "pinch_release_threshold": (0.01, 2.0, 0.01),
            "pinch_hold_seconds": (0.01, 5.0, 0.01),
            "double_pinch_min_interval": (0.0, 2.0, 0.01),
            "double_pinch_max_interval": (0.01, 5.0, 0.01),
            "finger_extension_angle": (1.0, 179.0, 1.0),
            "finger_curl_angle": (1.0, 179.0, 1.0),
            "thumb_extension_angle": (1.0, 179.0, 1.0),
            "thumb_curl_angle": (1.0, 179.0, 1.0),
            "thumb_up_vertical_margin": (0.0, 1.0, 0.01),
            "scroll_step_threshold": (0.001, 1.0, 0.001),
            "zoom_step_threshold": (0.001, 1.0, 0.001),
            "minimum_hand_confidence": (0.0, 1.0, 0.01),
        }
        self.gesture_thresholds: dict[str, QDoubleSpinBox | QSpinBox] = {}
        for name, (minimum, maximum, step) in ranges.items():
            control = self._double_spin(minimum, maximum, step, minimum, 3)
            self.gesture_thresholds[name] = control
            form.addRow(name.replace("_", " ").capitalize(), control)
        self.cursor_landmark_index = QSpinBox()
        self.cursor_landmark_index.setRange(0, 20)
        self.gesture_thresholds["cursor_landmark_index"] = self.cursor_landmark_index
        form.addRow("Cursor landmark index", self.cursor_landmark_index)
        panel.add_layout(form)
        self.page_layout.addWidget(panel)

    def _connect_autosave(self) -> None:
        """Debounce editable controls and persist changes automatically."""
        for control in (
            self.resolution,
            self.device_index,
            self.filter_name,
            self.theme,
        ):
            control.currentIndexChanged.connect(self._schedule_save)
        for control in (
            self.target_fps,
            self.monitor_index,
            self.max_step,
            self.filter_window,
            self.sensitivity,
            self.mouse_speed,
            self.dead_zone,
            self.edge_padding,
            self.acceleration,
            self.ema_alpha,
            self.one_euro_min_cutoff,
            self.one_euro_beta,
            *self.gesture_thresholds.values(),
        ):
            control.valueChanged.connect(self._schedule_save)
        for control in (self.model_path,):
            control.textEdited.connect(self._schedule_save)
        for control in (self.overlay_enabled, self.show_landmarks, self.show_fps):
            control.toggled.connect(self._schedule_save)

    def _schedule_save(self, *_: object) -> None:
        """Queue a short debounce so related UI edits become one YAML write."""
        if not self._loading:
            self._dirty = True
            self._autosave.start()

    def _theme_changed(self, *_: object) -> None:
        """Apply a user-selected theme and persist it with the autosave batch."""
        if not self._loading:
            self.theme_selected.emit(str(self.theme.currentData()))
            self._schedule_save()

    def refresh(self, snapshot: AppSnapshot) -> None:
        """Load persisted settings once, preserving active edits between refreshes."""
        if self._dirty:
            return
        self._loading = True
        camera = snapshot.settings.get("camera", {})
        cursor = snapshot.settings.get("cursor", {})
        smoothing = cursor.get("smoothing", {})
        hand_tracking = snapshot.settings.get("hand_tracking", {})
        self._set_combo(self.resolution, str(camera.get("resolution", "720p")))
        self.target_fps.setValue(int(camera.get("frames_per_second", 30)))
        device_index = camera.get("device_index")
        self._set_combo(
            self.device_index,
            "Auto detect" if device_index is None else str(device_index),
        )
        self.model_path.setText(
            str(hand_tracking.get("model_path", "models/hand_landmarker.task"))
        )
        self.monitor_index.setValue(int(cursor.get("monitor_index", 0)))
        self.sensitivity.setValue(float(cursor.get("sensitivity", 1.0)))
        self.mouse_speed.setValue(float(cursor.get("mouse_speed", 1.0)))
        self.dead_zone.setValue(float(cursor.get("dead_zone", 0.003)))
        self.edge_padding.setValue(float(cursor.get("edge_padding", 0.03)))
        self.acceleration.setValue(float(cursor.get("acceleration", 2.0)))
        self.max_step.setValue(int(cursor.get("max_cursor_step_px", 100)))
        self._set_combo(self.filter_name, str(smoothing.get("name", "one_euro")))
        self.filter_window.setValue(int(smoothing.get("window_size", 5)))
        self.ema_alpha.setValue(float(smoothing.get("alpha", 0.4)))
        self.one_euro_min_cutoff.setValue(float(smoothing.get("min_cutoff", 1.0)))
        self.one_euro_beta.setValue(float(smoothing.get("beta", 0.007)))
        self._set_combo(self.theme, snapshot.theme)
        ui = snapshot.settings.get("ui", {})
        overlay = ui.get("overlay", {})
        self.overlay_enabled.setChecked(bool(overlay.get("enabled", True)))
        self.show_landmarks.setChecked(bool(overlay.get("show_landmarks", True)))
        self.show_fps.setChecked(bool(overlay.get("show_fps", True)))
        thresholds = snapshot.settings.get("gesture_detection", {})
        for key, control in self.gesture_thresholds.items():
            if key in thresholds:
                control.setValue(thresholds[key])
        self._loaded = True
        self._loading = False

    def _save(self) -> None:
        """Emit nested settings values for application service processing."""
        camera_device = self.device_index.currentText()
        self.settings_saved.emit(
            {
                "camera": {
                    "device_index": (
                        None
                        if camera_device == "Auto detect"
                        else int(camera_device)
                    ),
                    "resolution": self.resolution.currentText(),
                    "frames_per_second": self.target_fps.value(),
                },
                "cursor": {
                    "monitor_index": self.monitor_index.value(),
                    "sensitivity": self.sensitivity.value(),
                    "mouse_speed": self.mouse_speed.value(),
                    "dead_zone": self.dead_zone.value(),
                    "edge_padding": self.edge_padding.value(),
                    "acceleration": self.acceleration.value(),
                    "max_cursor_step_px": self.max_step.value(),
                    "smoothing": {
                        "name": self.filter_name.currentData(),
                        "window_size": self.filter_window.value(),
                        "alpha": self.ema_alpha.value(),
                        "min_cutoff": self.one_euro_min_cutoff.value(),
                        "beta": self.one_euro_beta.value(),
                    },
                },
                "hand_tracking": {"model_path": self.model_path.text().strip()},
                "gesture_detection": {
                    key: control.value()
                    for key, control in self.gesture_thresholds.items()
                },
                "ui": {
                    "theme": self.theme.currentData(),
                    "overlay": {
                        "enabled": self.overlay_enabled.isChecked(),
                        "show_landmarks": self.show_landmarks.isChecked(),
                        "show_fps": self.show_fps.isChecked(),
                    },
                },
            }
        )
        self._dirty = False
        self._loaded = False

    def _reset_defaults(self) -> None:
        """Restore visible controls to packaged defaults."""
        defaults = load_settings()
        self._dirty = False
        self._loaded = False
        self.refresh(
            AppSnapshot(
                settings=defaults,
                theme=defaults.get("ui", {}).get("theme", "dark"),
            )
        )
        self._save()

    @staticmethod
    def _double_spin(
        minimum: float,
        maximum: float,
        step: float,
        value: float,
        decimals: int = 2,
    ) -> QDoubleSpinBox:
        """Create a consistently configured decimal control."""
        control = QDoubleSpinBox()
        control.setRange(minimum, maximum)
        control.setSingleStep(step)
        control.setDecimals(decimals)
        control.setValue(value)
        return control

    @staticmethod
    def _set_combo(combo: QComboBox, data: str) -> None:
        """Select a combo item by its user-data value or visible text."""
        index = combo.findData(data)
        if index < 0:
            index = combo.findText(data)
        if index >= 0:
            combo.setCurrentIndex(index)
