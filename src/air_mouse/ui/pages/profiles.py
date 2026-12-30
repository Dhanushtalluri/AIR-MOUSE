"""Profile selection and management page."""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QListWidget,
    QPushButton,
    QWidget,
)

from air_mouse.ui.models import AppSnapshot
from air_mouse.ui.pages.base import BasePage
from air_mouse.ui.widgets.components import NoticeBanner, Panel


class ProfilesPage(BasePage):
    """Manage reusable sets of cursor and gesture preferences."""

    profile_create_requested = Signal(str)
    profile_delete_requested = Signal(str)
    profile_select_requested = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        """Build profile list and selected-profile details."""
        super().__init__(
            "Profiles",
            "Keep different control settings ready for different tasks.",
            parent,
        )
        content = QHBoxLayout()
        content.setSpacing(15)

        list_panel = Panel("Your profiles", "Select a profile to review its settings")
        self.profile_list = QListWidget()
        self.profile_list.setMinimumWidth(250)
        self.profile_list.currentTextChanged.connect(self._show_profile)
        list_panel.add(self.profile_list)
        list_actions = QHBoxLayout()
        create_button = QPushButton("＋ New profile")
        create_button.clicked.connect(self._create_profile)
        delete_button = QPushButton("Delete")
        delete_button.setObjectName("dangerButton")
        delete_button.clicked.connect(self._delete_profile)
        list_actions.addWidget(create_button)
        list_actions.addWidget(delete_button)
        list_panel.add_layout(list_actions)

        detail_panel = Panel("Profile details", "Configuration overview")
        self.profile_title = QLabel("Default")
        self.profile_title.setObjectName("pageTitle")
        self.profile_description = QLabel("Balanced everyday control")
        self.profile_description.setObjectName("muted")
        self.profile_description.setWordWrap(True)
        detail_panel.add(self.profile_title)
        detail_panel.add(self.profile_description)
        self.summary = QLabel("Settings are inherited from the selected profile.")
        self.summary.setObjectName("muted")
        detail_panel.add(self.summary)
        self.active_label = QLabel("Current profile")
        self.active_label.setObjectName("pill")
        detail_panel.add(self.active_label)
        activate_button = QPushButton("Use this profile")
        activate_button.setObjectName("primaryButton")
        activate_button.clicked.connect(self._activate_profile)
        detail_panel.add(activate_button)
        content.addWidget(list_panel, 1)
        content.addWidget(detail_panel, 2)
        self.page_layout.addLayout(content, 1)
        self.page_layout.addWidget(
            NoticeBanner(
                "Profiles are managed by the application service. The current local "
                "service saves profile changes automatically to your YAML settings."
            )
        )
        self.page_layout.addStretch(1)
        self._active_profile = "Default"
        self._descriptions: dict[str, str] = {}

    def refresh(self, snapshot: AppSnapshot) -> None:
        """Update profile names while preserving current selection."""
        selected_item = self.profile_list.currentItem()
        selected = selected_item.text() if selected_item else None
        names = [profile.name for profile in snapshot.profiles]
        current_names = [
            self.profile_list.item(index).text()
            for index in range(self.profile_list.count())
        ]
        if names != current_names:
            self.profile_list.blockSignals(True)
            self.profile_list.clear()
            self.profile_list.addItems(names)
            self.profile_list.blockSignals(False)
        self._active_profile = snapshot.active_profile
        self._descriptions = {
            profile.name: profile.description for profile in snapshot.profiles
        }
        target = selected if selected in names else snapshot.active_profile
        if target:
            matches = self.profile_list.findItems(target, Qt.MatchFlag.MatchExactly)
            if matches:
                self.profile_list.setCurrentItem(matches[0])
        current = self.profile_list.currentItem()
        self._show_profile(current.text() if current else "")

    def _show_profile(self, name: str) -> None:
        """Update details for the selected profile."""
        if not name:
            return
        self.profile_title.setText(name)
        self.profile_description.setText(
            self._descriptions.get(name, "Custom profile settings")
        )
        status = "Current profile" if name == self._active_profile else "Available profile"
        self.active_label.setText(status)

    def _create_profile(self) -> None:
        """Ask for a new profile name and send it to the service layer."""
        name, accepted = QInputDialog.getText(self, "New profile", "Profile name")
        if accepted and name.strip():
            self.profile_create_requested.emit(name.strip())

    def _delete_profile(self) -> None:
        """Request deletion of the currently selected profile."""
        item = self.profile_list.currentItem()
        if item is not None:
            self.profile_delete_requested.emit(item.text())

    def _activate_profile(self) -> None:
        """Request activation of the currently selected profile."""
        item = self.profile_list.currentItem()
        if item is not None:
            self.profile_select_requested.emit(item.text())
