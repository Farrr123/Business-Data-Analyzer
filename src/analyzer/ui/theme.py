"""Calm light-mode design tokens, cross-platform QSS, shadows, and loading overlay."""

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QPainter
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QGraphicsBlurEffect,
    QGraphicsDropShadowEffect,
    QLabel,
    QProgressBar,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

# Core Apple-inspired calm light-mode tokens
APP_CANVAS = "#F4F6F9"
SIDEBAR_BG = "#ECEFF4"
SIDEBAR_BORDER = "#DDE3EC"
CARD_BG = "#FFFFFF"
CARD_BORDER = "#E4E9F1"

PRIMARY_NAVY = "#1B2A4A"
PRIMARY_NAVY_HOVER = "#243860"
ACCENT_BLUE = "#2E6B9E"

TEXT_PRIMARY = "#1C2433"
TEXT_SECONDARY = "#526075"
TEXT_MUTED = "#7B8798"

# Soft semantic badge tokens
BADGE_SUCCESS_BG = "#E8F8F0"
BADGE_SUCCESS_FG = "#1E8449"
BADGE_WARNING_BG = "#FEF9E7"
BADGE_WARNING_FG = "#7D6608"
BADGE_ERROR_BG = "#FDEDEC"
BADGE_ERROR_FG = "#B03A2E"
BADGE_INFO_BG = "#EBF3FA"
BADGE_INFO_FG = "#2E6B9E"
BADGE_NEUTRAL_BG = "#EEF2F7"
BADGE_NEUTRAL_FG = "#475569"

SEGMENT_TRACK_BG = "#E6EBF2"

PREFERRED_FONT_FAMILIES: tuple[str, ...] = (
    "SF Pro Text",
    "Segoe UI",
    "Inter",
    "Ubuntu",
    "DejaVu Sans",
)
FONT_STACK = '"SF Pro Text", "Segoe UI", "Inter", "Ubuntu", "DejaVu Sans", sans-serif'


def resolve_ui_font_family() -> str:
    """Pick the best available installed UI font across macOS, Windows, and Linux."""
    installed = set(QFontDatabase.families())
    for candidate in PREFERRED_FONT_FAMILIES:
        if candidate in installed:
            return candidate
    return QFont().defaultFamily()


def configure_application_font(app: QApplication) -> None:
    """Apply a DPI-friendly cross-platform point-sized default UI font."""
    family = resolve_ui_font_family()
    font = QFont(family, 10)
    font.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
    app.setFont(font)


def apply_card_shadow(
    widget: QWidget,
    *,
    blur_radius: float = 18.0,
    y_offset: float = 4.0,
    alpha: int = 18,
) -> QGraphicsDropShadowEffect:
    """Attach a subtle layered drop shadow to a floating card widget."""
    shadow = QGraphicsDropShadowEffect(widget)
    shadow.setBlurRadius(blur_radius)
    shadow.setOffset(0.0, y_offset)
    shadow.setColor(QColor(27, 42, 74, alpha))
    widget.setGraphicsEffect(shadow)
    return shadow


def polish_widget(widget: QWidget) -> None:
    """Re-evaluate dynamic property QSS selectors on a widget."""
    style = widget.style()
    if style is not None:
        style.unpolish(widget)
        style.polish(widget)
    widget.update()


def set_badge_style(label: QLabel, variant: str, text: str | None = None) -> None:
    """Update a pill badge QLabel's semantic variant."""
    if text is not None:
        label.setText(text)
    label.setProperty("badge", variant)
    label.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Preferred)
    polish_widget(label)


def build_stylesheet() -> str:
    """Return the application-wide calm light-mode Qt Style Sheet."""
    return f"""
    QWidget {{
        font-family: {FONT_STACK};
        font-size: 13px;
        color: {TEXT_PRIMARY};
    }}

    QMainWindow,
    QWidget#centralCanvas,
    QWidget#workspaceWrapper,
    QWidget#workspaceContent,
    QScrollArea#pageScrollArea,
    QWidget#pageScrollContents {{
        background-color: {APP_CANVAS};
        border: none;
    }}

    /* Frosted Left Sidebar */
    QFrame#frostedSidebar {{
        background-color: {SIDEBAR_BG};
        border-right: 1px solid {SIDEBAR_BORDER};
    }}

    QLabel#sidebarAppTitle {{
        font-size: 15px;
        font-weight: 700;
        color: {PRIMARY_NAVY};
        background: transparent;
    }}

    QLabel#sidebarCaption {{
        font-size: 10px;
        font-weight: 700;
        color: {TEXT_MUTED};
        letter-spacing: 0.7px;
        background: transparent;
    }}

    QPushButton[navItem="true"] {{
        background-color: transparent;
        color: {TEXT_SECONDARY};
        border: none;
        border-radius: 10px;
        padding: 9px 12px;
        text-align: left;
        font-size: 13px;
        font-weight: 500;
    }}

    QPushButton[navItem="true"]:hover {{
        background-color: #E1E7F0;
        color: {TEXT_PRIMARY};
    }}

    QPushButton[navItem="true"]:checked {{
        background-color: {ACCENT_BLUE};
        color: #FFFFFF;
        font-weight: 600;
    }}

    /* Top Toolbar */
    QFrame#topToolbar {{
        background-color: {CARD_BG};
        border-bottom: 1px solid {CARD_BORDER};
    }}

    /* Floating Cards */
    QFrame[card="true"] {{
        background-color: {CARD_BG};
        border: 1px solid {CARD_BORDER};
        border-radius: 14px;
    }}

    QFrame[subcard="true"] {{
        background-color: #FAFBFD;
        border: 1px solid {CARD_BORDER};
        border-radius: 10px;
    }}

    QFrame#previewEmptyBox {{
        background-color: #FAFBFD;
        border: 1px dashed #D8E1EC;
        border-radius: 10px;
    }}

    QLabel[role="pageTitle"] {{
        font-size: 19px;
        font-weight: 700;
        color: {PRIMARY_NAVY};
        background: transparent;
    }}

    QLabel[role="pageSubtitle"] {{
        font-size: 13px;
        color: {TEXT_SECONDARY};
        background: transparent;
    }}

    QLabel[role="cardTitle"] {{
        font-size: 14px;
        font-weight: 600;
        color: {TEXT_PRIMARY};
        background: transparent;
    }}

    QLabel[role="cardSubtitle"] {{
        font-size: 12px;
        color: {TEXT_MUTED};
        background: transparent;
    }}

    QLabel[role="kpiLabel"] {{
        font-size: 11px;
        font-weight: 700;
        color: {TEXT_MUTED};
        letter-spacing: 0.4px;
        background: transparent;
    }}

    QLabel[role="kpiValue"] {{
        font-size: 20px;
        font-weight: 700;
        color: {PRIMARY_NAVY};
        background: transparent;
    }}

    QLabel[role="sectionLabel"] {{
        font-size: 11px;
        font-weight: 700;
        color: {TEXT_MUTED};
        letter-spacing: 0.5px;
        background: transparent;
    }}

    /* Calm Drag & Drop Zone */
    QFrame#dropZone {{
        background-color: #FAFBFD;
        border: 1.5px dashed #C8D3E1;
        border-radius: 12px;
    }}

    QFrame#dropZone[dragActive="true"] {{
        background-color: #EEF5FC;
        border: 2px dashed {ACCENT_BLUE};
    }}

    /* Segmented Control Pill Track */
    QFrame#segmentedTrack {{
        background-color: {SEGMENT_TRACK_BG};
        border: 1px solid #DCE3ED;
        border-radius: 10px;
    }}

    QPushButton[segment="true"] {{
        background-color: transparent;
        color: {TEXT_SECONDARY};
        border: 1px solid transparent;
        border-radius: 7px;
        padding: 5px 14px;
        font-size: 12px;
        font-weight: 600;
    }}

    QPushButton[segment="true"]:hover {{
        color: {TEXT_PRIMARY};
    }}

    QPushButton[segment="true"]:checked {{
        background-color: {CARD_BG};
        color: {PRIMARY_NAVY};
        border: 1px solid #D5DEE9;
    }}

    /* Buttons */
    QPushButton#primaryCta {{
        background-color: {PRIMARY_NAVY};
        color: #FFFFFF;
        border: none;
        border-radius: 17px;
        padding: 8px 20px;
        font-size: 13px;
        font-weight: 600;
    }}

    QPushButton#primaryCta:hover {{
        background-color: {PRIMARY_NAVY_HOVER};
    }}

    QPushButton#primaryCta:disabled {{
        background-color: #C2CBD8;
        color: #F4F6F9;
    }}

    QPushButton[secondary="true"] {{
        background-color: {CARD_BG};
        color: {TEXT_PRIMARY};
        border: 1px solid #D3DCE8;
        border-radius: 9px;
        padding: 6px 14px;
        font-weight: 500;
    }}

    QPushButton[secondary="true"]:hover {{
        background-color: #F3F6FA;
        border-color: #B8C6D8;
    }}

    QPushButton[secondary="true"]:disabled {{
        background-color: #F5F7FA;
        color: {TEXT_MUTED};
        border-color: #E2E8F0;
    }}

    QPushButton[ghost="true"] {{
        background-color: #EEF3F9;
        color: {ACCENT_BLUE};
        border: none;
        border-radius: 9px;
        padding: 6px 13px;
        font-weight: 600;
    }}

    QPushButton[ghost="true"]:hover {{
        background-color: #E1ECF7;
    }}

    QPushButton#disclosureToggle {{
        background-color: transparent;
        color: {ACCENT_BLUE};
        border: none;
        padding: 3px 2px;
        font-size: 12px;
        font-weight: 600;
        text-align: left;
    }}

    QPushButton#disclosureToggle:hover {{
        color: {PRIMARY_NAVY};
    }}

    QPushButton#bannerActionBtn {{
        background-color: {BADGE_SUCCESS_FG};
        color: #FFFFFF;
        border: none;
        border-radius: 11px;
        padding: 4px 12px;
        font-size: 11px;
        font-weight: 600;
    }}

    QPushButton#bannerActionBtn:hover {{
        background-color: #166B3A;
    }}

    QPushButton#bannerCloseBtn {{
        background-color: transparent;
        border: none;
        border-radius: 6px;
        padding: 3px;
    }}

    QPushButton#bannerCloseBtn:hover {{
        background-color: rgba(27, 42, 74, 0.08);
    }}

    /* Form Controls */
    QComboBox {{
        background-color: {CARD_BG};
        border: 1px solid #D5DEE9;
        border-radius: 8px;
        padding: 5px 28px 5px 10px;
        min-height: 20px;
        color: {TEXT_PRIMARY};
    }}

    QComboBox:hover {{
        border-color: #B3C2D4;
    }}

    QComboBox:focus {{
        border: 1.5px solid {ACCENT_BLUE};
    }}

    QComboBox:disabled {{
        background-color: #F3F5F8;
        color: {TEXT_MUTED};
    }}

    QComboBox::drop-down {{
        border: none;
        width: 24px;
    }}

    QComboBox QAbstractItemView {{
        background-color: {CARD_BG};
        border: 1px solid {CARD_BORDER};
        selection-background-color: #EBF3FA;
        selection-color: {TEXT_PRIMARY};
        outline: none;
        padding: 4px;
    }}

    QLineEdit {{
        background-color: {CARD_BG};
        border: 1px solid #D5DEE9;
        border-radius: 8px;
        padding: 5px 10px;
        min-height: 20px;
        color: {TEXT_PRIMARY};
    }}

    QLineEdit:hover {{
        border-color: #B3C2D4;
    }}

    QLineEdit:focus {{
        border: 1.5px solid {ACCENT_BLUE};
    }}

    QLineEdit:disabled {{
        background-color: #F3F5F8;
        color: {TEXT_MUTED};
    }}

    QSpinBox,
    QDoubleSpinBox {{
        background-color: {CARD_BG};
        border: 1px solid #D5DEE9;
        border-radius: 8px;
        padding: 5px 10px;
        min-height: 20px;
        color: {TEXT_PRIMARY};
    }}

    QSpinBox:focus,
    QDoubleSpinBox:focus {{
        border: 1.5px solid {ACCENT_BLUE};
    }}

    /* Pill Status Badges */
    QLabel[badge="success"] {{
        background-color: {BADGE_SUCCESS_BG};
        color: {BADGE_SUCCESS_FG};
        border-radius: 10px;
        padding: 3px 10px;
        font-size: 11px;
        font-weight: 600;
    }}

    QLabel[badge="warning"] {{
        background-color: {BADGE_WARNING_BG};
        color: {BADGE_WARNING_FG};
        border-radius: 10px;
        padding: 3px 10px;
        font-size: 11px;
        font-weight: 600;
    }}

    QLabel[badge="error"] {{
        background-color: {BADGE_ERROR_BG};
        color: {BADGE_ERROR_FG};
        border-radius: 10px;
        padding: 3px 10px;
        font-size: 11px;
        font-weight: 600;
    }}

    QLabel[badge="info"] {{
        background-color: {BADGE_INFO_BG};
        color: {BADGE_INFO_FG};
        border-radius: 10px;
        padding: 3px 10px;
        font-size: 11px;
        font-weight: 600;
    }}

    QLabel[badge="neutral"] {{
        background-color: {BADGE_NEUTRAL_BG};
        color: {BADGE_NEUTRAL_FG};
        border-radius: 10px;
        padding: 3px 10px;
        font-size: 11px;
        font-weight: 600;
    }}

    /* Feedback & Coverage Banners */
    QFrame#feedbackBanner[bannerType="success"],
    QFrame[banner="success"] {{
        background-color: {BADGE_SUCCESS_BG};
        border: 1px solid #BEE5CF;
        border-radius: 10px;
    }}

    QFrame#feedbackBanner[bannerType="warning"],
    QFrame[banner="warning"] {{
        background-color: {BADGE_WARNING_BG};
        border: 1px solid #F3E0A2;
        border-radius: 10px;
    }}

    QFrame#feedbackBanner[bannerType="error"],
    QFrame[banner="error"] {{
        background-color: {BADGE_ERROR_BG};
        border: 1px solid #F2C2BE;
        border-radius: 10px;
    }}

    /* Pure #FFFFFF Table View & Viewport */
    QTableView,
    QAbstractScrollArea::corner {{
        background-color: {CARD_BG};
        alternate-background-color: #FAFBFD;
        border: 1px solid {CARD_BORDER};
        border-radius: 10px;
        gridline-color: #EEF2F7;
        selection-background-color: #EBF3FA;
        selection-color: {TEXT_PRIMARY};
    }}

    QHeaderView {{
        background-color: #F6F8FB;
    }}

    QHeaderView::section {{
        background-color: #F6F8FB;
        color: {TEXT_SECONDARY};
        font-size: 12px;
        font-weight: 600;
        padding: 7px 10px;
        border: none;
        border-bottom: 1px solid {CARD_BORDER};
        border-right: 1px solid #EEF2F7;
    }}

    /* Progress Bar */
    QProgressBar {{
        background-color: {SIDEBAR_BG};
        border: none;
        border-radius: 5px;
        height: 10px;
        text-align: center;
    }}

    QProgressBar::chunk {{
        background-color: {ACCENT_BLUE};
        border-radius: 5px;
    }}

    /* Status Bar */
    QStatusBar {{
        background-color: {CARD_BG};
        border-top: 1px solid {CARD_BORDER};
        color: {TEXT_SECONDARY};
        font-size: 12px;
    }}
    """


class LoadingOverlay(QWidget):
    """Translucent frosted overlay with workspace blur and a centered progress card."""

    def __init__(
        self,
        parent: QWidget,
        *,
        blur_target: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._blur_target = blur_target
        self._blur_effect: QGraphicsBlurEffect | None = None
        if blur_target is not None:
            self._blur_effect = QGraphicsBlurEffect(blur_target)
            self._blur_effect.setBlurRadius(6.0)
            self._blur_effect.setEnabled(False)
            blur_target.setGraphicsEffect(self._blur_effect)

        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.hide()
        parent.installEventFilter(self)

        outer_layout = QVBoxLayout(self)
        outer_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self._card = QFrame(self)
        self._card.setProperty("card", True)
        self._card.setFixedWidth(340)
        apply_card_shadow(self._card, blur_radius=24.0, y_offset=6.0, alpha=26)

        card_layout = QVBoxLayout(self._card)
        card_layout.setContentsMargins(24, 22, 24, 22)
        card_layout.setSpacing(10)

        self._title_label = QLabel("Running Analysis…", self._card)
        self._title_label.setProperty("role", "cardTitle")
        self._title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self._stage_label = QLabel("Preparing pipeline…", self._card)
        self._stage_label.setProperty("role", "cardSubtitle")
        self._stage_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._stage_label.setWordWrap(True)

        self._progress_bar = QProgressBar(self._card)
        self._progress_bar.setRange(0, 100)
        self._progress_bar.setValue(0)
        self._progress_bar.setTextVisible(False)
        self._progress_bar.setFixedHeight(8)

        card_layout.addWidget(self._title_label)
        card_layout.addWidget(self._stage_label)
        card_layout.addSpacing(4)
        card_layout.addWidget(self._progress_bar)

        outer_layout.addWidget(self._card)

    def start(
        self,
        stage_text: str = "Starting analysis…",
        percent: int = 5,
        *,
        title: str = "Running Analysis…",
    ) -> None:
        """Show the frosted overlay, enable workspace blur, and reset progress."""
        self._title_label.setText(title)
        self.update_progress(stage_text, percent)
        if self._blur_effect is not None:
            self._blur_effect.setEnabled(True)
        parent = self.parentWidget()
        if parent is not None:
            self.setGeometry(parent.rect())
        self.raise_()
        self.show()

    def update_progress(self, stage_text: str, percent: int) -> None:
        """Update displayed stage message and clamped progress bar value."""
        self._stage_label.setText(stage_text)
        self._progress_bar.setValue(max(0, min(100, int(percent))))

    def stop(self) -> None:
        """Hide the overlay and restore crisp unblurred workspace rendering."""
        if self._blur_effect is not None:
            self._blur_effect.setEnabled(False)
        self.hide()

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        """Keep the overlay sized to fill its parent workspace widget."""
        if watched is self.parentWidget() and event.type() == QEvent.Type.Resize:
            parent = self.parentWidget()
            if parent is not None:
                self.setGeometry(parent.rect())
        return super().eventFilter(watched, event)

    def paintEvent(self, event) -> None:
        """Paint a soft translucent frost veil above the blurred workspace."""
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(244, 246, 249, 185))
        painter.end()
        super().paintEvent(event)
