"""Application-wide light and dark themes."""

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QApplication


class ThemeManager(QObject):
    """Apply the selected Qt stylesheet and broadcast theme changes."""

    theme_changed = Signal(str)

    def __init__(self, app: QApplication | None = None, theme: str = "dark") -> None:
        """Create a theme manager using dark mode by default."""
        super().__init__()
        self._app = app
        self._theme = theme if theme in {"dark", "light"} else "dark"
        if app is not None:
            self.apply(app)

    @property
    def theme(self) -> str:
        """Return the active theme identifier."""
        return self._theme

    def apply(self, app: QApplication) -> None:
        """Install the active theme stylesheet on ``app``."""
        app.setStyle("Fusion")
        app.setStyleSheet(self.stylesheet(self._theme))

    def set_theme(self, theme: str, app: QApplication | None = None) -> None:
        """Apply and announce a supported theme selection."""
        if theme not in {"dark", "light"}:
            raise ValueError("Theme must be 'dark' or 'light'.")
        if theme == self._theme:
            return
        self._theme = theme
        selected_app = app or self._app or QApplication.instance()
        if selected_app is not None:
            self.apply(selected_app)
        self.theme_changed.emit(theme)

    @staticmethod
    def stylesheet(theme: str) -> str:
        """Return the shared application stylesheet for a named theme."""
        if theme == "light":
            colors = {
                "window": "#F4F6FA",
                "sidebar": "#FFFFFF",
                "surface": "#FFFFFF",
                "surface_alt": "#F8FAFD",
                "border": "#E5E9F0",
                "text": "#182230",
                "muted": "#697586",
                "accent": "#4F6BFA",
                "accent_hover": "#4059E2",
                "input": "#FFFFFF",
                "selected": "#EEF1FF",
                "success": "#138A5B",
                "warning": "#B87813",
                "danger": "#C14848",
            }
        else:
            colors = {
                "window": "#0D111A",
                "sidebar": "#111722",
                "surface": "#151D2A",
                "surface_alt": "#1A2433",
                "border": "#273346",
                "text": "#EDF2FA",
                "muted": "#8D9AAF",
                "accent": "#7890FF",
                "accent_hover": "#91A4FF",
                "input": "#101722",
                "selected": "#202B48",
                "success": "#46C38C",
                "warning": "#F2B857",
                "danger": "#F07878",
            }
        c = colors
        return f"""
            QWidget {{
                color: {c['text']};
                font-family: 'Segoe UI', 'Inter', sans-serif;
                font-size: 13px;
                background: {c['window']};
            }}
            QMainWindow {{ background: {c['window']}; }}
            QFrame#sidebar {{ background: {c['sidebar']}; border-right: 1px solid {c['border']}; }}
            QFrame#topbar {{ background: {c['window']}; border-bottom: 1px solid {c['border']}; }}
            QFrame#surface, QFrame#metricCard {{
                background: {c['surface']}; border: 1px solid {c['border']};
                border-radius: 14px;
            }}
            QFrame#surfaceAlt {{ background: {c['surface_alt']}; border: 1px solid {c['border']}; border-radius: 12px; }}
            QWidget#liveOverlayWindow {{ background: transparent; }}
            QFrame#liveOverlay {{ background: {c['surface']}; border: 1px solid {c['border']}; border-radius: 14px; }}
            QFrame#overlayMetric {{ background: {c['surface_alt']}; border: 1px solid {c['border']}; border-radius: 9px; }}
            QLabel#overlayTitle {{ color: {c['text']}; font-size: 10px; font-weight: 800; letter-spacing: 1px; }}
            QLabel#overlayState {{ color: {c['success']}; font-size: 10px; font-weight: 700; }}
            QLabel#overlayMetricLabel {{ color: {c['muted']}; font-size: 9px; font-weight: 700; }}
            QLabel#overlayMetricValue {{ color: {c['text']}; font-size: 15px; font-weight: 700; }}
            QLabel#pageTitle {{ font-size: 27px; font-weight: 700; color: {c['text']}; }}
            QLabel#pageSubtitle, QLabel#muted {{ color: {c['muted']}; }}
            QLabel#metricValue {{ font-size: 27px; font-weight: 700; }}
            QLabel#metricLabel {{ color: {c['muted']}; font-size: 12px; }}
            QLabel#brandTitle {{ font-size: 16px; font-weight: 700; }}
            QLabel#brandMark {{ color: {c['accent']}; font-size: 22px; font-weight: 800; }}
            QLabel#sectionTitle {{ font-size: 15px; font-weight: 650; }}
            QLabel#pill {{ background: {c['selected']}; border-radius: 10px; padding: 5px 10px; color: {c['accent']}; font-weight: 600; }}
            QLabel#notice {{ background: {c['selected']}; border: 1px solid {c['border']}; border-radius: 10px; padding: 10px 12px; color: {c['text']}; }}
            QPushButton {{
                background: {c['surface_alt']}; border: 1px solid {c['border']};
                border-radius: 9px; padding: 9px 14px; font-weight: 600;
            }}
            QPushButton:hover {{ border-color: {c['accent']}; }}
            QPushButton:pressed {{ background: {c['selected']}; }}
            QPushButton:disabled {{ color: {c['muted']}; }}
            QPushButton#primaryButton {{ background: {c['accent']}; color: white; border: none; }}
            QPushButton#primaryButton:hover {{ background: {c['accent_hover']}; }}
            QPushButton#dangerButton {{ color: {c['danger']}; }}
            QPushButton#navButton {{
                text-align: left; background: transparent; border: none;
                color: {c['muted']}; padding: 11px 12px; border-radius: 9px;
            }}
            QPushButton#navButton:hover {{ background: {c['surface_alt']}; color: {c['text']}; }}
            QPushButton#navButton:checked {{ background: {c['selected']}; color: {c['accent']}; }}
            QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QPlainTextEdit, QTextEdit {{
                background: {c['input']}; border: 1px solid {c['border']};
                border-radius: 8px; padding: 8px 10px; selection-background-color: {c['accent']};
            }}
            QComboBox::drop-down {{ border: none; width: 25px; }}
            QCheckBox {{ spacing: 8px; }}
            QCheckBox::indicator {{ width: 17px; height: 17px; }}
            QSlider::groove:horizontal {{ background: {c['border']}; height: 5px; border-radius: 2px; }}
            QSlider::handle:horizontal {{ background: {c['accent']}; width: 15px; margin: -5px 0; border-radius: 7px; }}
            QProgressBar {{ background: {c['surface_alt']}; border: none; border-radius: 5px; height: 8px; text-align: center; }}
            QProgressBar::chunk {{ background: {c['accent']}; border-radius: 5px; }}
            QTableWidget, QListWidget {{ background: {c['surface']}; border: 1px solid {c['border']}; border-radius: 10px; gridline-color: {c['border']}; }}
            QHeaderView::section {{ background: {c['surface_alt']}; color: {c['muted']}; border: none; padding: 9px; font-weight: 600; }}
            QScrollArea {{ border: none; background: transparent; }}
            QScrollBar:vertical {{ background: transparent; width: 9px; margin: 3px; }}
            QScrollBar::handle:vertical {{ background: {c['border']}; border-radius: 4px; min-height: 22px; }}
            QStatusBar {{ background: {c['sidebar']}; border-top: 1px solid {c['border']}; color: {c['muted']}; }}
            QToolTip {{ background: {c['surface']}; color: {c['text']}; border: 1px solid {c['border']}; padding: 5px; }}
        """
