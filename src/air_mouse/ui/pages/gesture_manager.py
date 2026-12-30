"""Gesture enablement, confidence, cooldown, and priority controls."""

from PySide6.QtCore import QTimer, Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QDoubleSpinBox,
    QHeaderView,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSlider,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QWidget,
)

from air_mouse.ui.models import AppSnapshot, GesturePreference
from air_mouse.ui.pages.base import BasePage
from air_mouse.ui.widgets.components import NoticeBanner

GESTURE_NAMES = {
    "move": "Cursor movement",
    "click": "Left click",
    "right_click": "Right click",
    "double_click": "Double click",
    "drag": "Drag",
    "scroll": "Two-finger scroll",
    "zoom": "Zoom",
    "screenshot": "Screenshot",
    "volume": "Volume",
    "brightness": "Brightness",
    "application": "Application command",
}


class GestureManagerPage(BasePage):
    """Edit gesture enablement and trigger policy without implementing detection."""

    preferences_saved = Signal(dict)

    def __init__(self, parent: QWidget | None = None) -> None:
        """Build an editable table of gesture preferences."""
        super().__init__(
            "Gesture manager",
            "Enable controls and tune confidence, cooldown, and arbitration priority.",
            parent,
        )
        self._loaded = False
        self._dirty = False
        self._autosave = QTimer(self)
        self._autosave.setSingleShot(True)
        self._autosave.setInterval(450)
        self._autosave.timeout.connect(self._save)
        self._editors: dict[
            str,
            tuple[QCheckBox, QSlider, QLabel, QDoubleSpinBox, QSpinBox],
        ] = {}

        self.page_layout.addWidget(
            NoticeBanner(
                "Gesture policies are editable here. Recognition criteria and runtime "
                "actions are supplied by the application service."
            )
        )
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(
            ["Gesture", "Enabled", "Confidence", "Cooldown", "Priority"]
        )
        self.table.verticalHeader().setVisible(False)
        self.table.setAlternatingRowColors(False)
        self.table.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.horizontalHeader().setSectionResizeMode(
            0,
            QHeaderView.ResizeMode.Stretch,
        )
        self.table.setMinimumHeight(530)
        self._build_rows()
        self.page_layout.addWidget(self.table, 1)

        footer = QHBoxLayout()
        self.status_label = QLabel("Changes are applied by the runtime service.")
        self.status_label.setObjectName("muted")
        footer.addWidget(self.status_label)
        footer.addStretch(1)
        save_button = QPushButton("Save gesture settings")
        save_button.setObjectName("primaryButton")
        save_button.clicked.connect(self._save)
        footer.addWidget(save_button)
        self.page_layout.addLayout(footer)

    def _build_rows(self) -> None:
        """Create stable editor widgets for every supported gesture identifier."""
        self.table.setRowCount(len(GESTURE_NAMES))
        for row, (gesture_id, label) in enumerate(GESTURE_NAMES.items()):
            self.table.setItem(row, 0, QTableWidgetItem(label))
            enabled = QCheckBox()
            enabled.setChecked(True)
            enabled.stateChanged.connect(self._mark_dirty)
            enabled_host = QWidget()
            enabled_layout = QHBoxLayout(enabled_host)
            enabled_layout.setContentsMargins(12, 0, 0, 0)
            enabled_layout.addWidget(enabled)
            self.table.setCellWidget(row, 1, enabled_host)

            confidence = QSlider(Qt.Orientation.Horizontal)
            confidence.setRange(0, 100)
            confidence.setValue(75)
            confidence_label = QLabel("75%")
            confidence_label.setMinimumWidth(38)
            confidence_label.setObjectName("muted")
            confidence_row = QWidget()
            confidence_layout = QHBoxLayout(confidence_row)
            confidence_layout.setContentsMargins(6, 0, 6, 0)
            confidence_layout.addWidget(confidence, 1)
            confidence_layout.addWidget(confidence_label)
            confidence.valueChanged.connect(
                lambda value, result=confidence_label: result.setText(f"{value}%")
            )
            confidence.valueChanged.connect(self._mark_dirty)
            self.table.setCellWidget(row, 2, confidence_row)

            cooldown = QDoubleSpinBox()
            cooldown.setRange(0, 10)
            cooldown.setSingleStep(0.05)
            cooldown.setSuffix(" s")
            cooldown.setDecimals(2)
            cooldown.valueChanged.connect(self._mark_dirty)
            self.table.setCellWidget(row, 3, cooldown)

            priority = QSpinBox()
            priority.setRange(0, 100)
            priority.valueChanged.connect(self._mark_dirty)
            self.table.setCellWidget(row, 4, priority)
            self.table.setRowHeight(row, 55)
            self._editors[gesture_id] = (
                enabled,
                confidence,
                confidence_label,
                cooldown,
                priority,
            )

    def refresh(self, snapshot: AppSnapshot) -> None:
        """Load service settings once unless the user has unsaved edits."""
        if self._loaded and self._dirty:
            return
        for gesture_id, editors in self._editors.items():
            preference = snapshot.gestures.get(gesture_id, GesturePreference())
            enabled, confidence, confidence_label, cooldown, priority = editors
            enabled.blockSignals(True)
            confidence.blockSignals(True)
            cooldown.blockSignals(True)
            priority.blockSignals(True)
            enabled.setChecked(preference.enabled)
            confidence.setValue(round(preference.confidence_threshold * 100))
            confidence_label.setText(f"{confidence.value()}%")
            cooldown.setValue(preference.cooldown_seconds)
            priority.setValue(preference.priority)
            enabled.blockSignals(False)
            confidence.blockSignals(False)
            cooldown.blockSignals(False)
            priority.blockSignals(False)
        self._loaded = True
        self._dirty = False

    def _mark_dirty(self, *_: object) -> None:
        """Track edits so periodic state refreshes do not overwrite them."""
        self._dirty = True
        self.status_label.setText("Unsaved changes")
        self._autosave.start()

    def _save(self) -> None:
        """Emit values as typed preferences to the application service."""
        values = {
            gesture_id: GesturePreference(
                enabled=enabled.isChecked(),
                confidence_threshold=confidence.value() / 100.0,
                cooldown_seconds=cooldown.value(),
                priority=priority.value(),
            )
            for gesture_id, (
                enabled,
                confidence,
                _confidence_label,
                cooldown,
                priority,
            ) in self._editors.items()
        }
        self._dirty = False
        self.preferences_saved.emit(values)
        self.status_label.setText("Gesture settings saved")
