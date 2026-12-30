"""Central design tokens + appearance preferences (single design system)."""

from __future__ import annotations

from PySide6.QtCore import QObject, QSettings, Signal
from PySide6.QtGui import QColor, QBrush, QLinearGradient, QRadialGradient
from PySide6.QtWidgets import QApplication, QWidget

BG_DEEP = "#0a0c10"
BG_SURFACE = "#121722"
BG_PANEL = BG_SURFACE
BG_SURFACE_HI = "#1a2230"
BG_INPUT = "#0e121a"
BG_SCROLL = "#0d1119"
GLASS_SURFACE = "#131a2e"
GLASS_SURFACE_HOVER = "#1b2438"

BORDER = "#303b4c"
BORDER_HOVER = "#4b5870"
BORDER_GLASS = "#48566a"

ACCENT = "#a3eee2"
ACCENT_DIM = "#78d8cb"
ACCENT_DEEP = "#4db7ae"
ACCENT_VIOLET = "#c7b6ff"
ACCENT_VIOLET_DIM = "#a690f2"
ACCENT_SKY = "#b9e4ff"
ACCENT_PINK = "#f3bfdc"
ACCENT_AMBER = "#ffe3a3"
GRADIENT_CENTRE = "#f5f2ff"
GRADIENT_EDGE = "#8f73d8"

TEXT_PRIMARY = "#f4f6fb"
TEXT_SECONDARY = "#b4c0d3"
TEXT_MUTED = "#8a98ad"
TEXT_ON_ACCENT = "#10202a"

DANGER = "#ff9ca8"
SUCCESS = "#a7e7b6"
WARNING = "#f6db95"

TIER_COLORS: dict[str, str] = {
    "SSS": "#86efff", "SS": "#ef7ce0", "S": "#f7c34d",
    "A": "#b37dff", "B": "#4bd8e8", "C": "#52a3ff",
    "D": "#a3bfde", "E": "#69788c", "F": "#b9394f",
}

TIER_SECONDARY_COLORS: dict[str, str] = {
    "SSS": "#ff8fe0", "SS": "#9972ff", "S": "#ffeca3",
    "A": "#704ade", "B": "#3987ff", "C": "#3968e0",
    "D": "#627fa4", "E": "#2d3849", "F": "#531325",
}

TIER_TERTIARY_COLORS: dict[str, str] = {
    "SSS": "#ffde84", "SS": "#ff9acf", "S": "#b2701e",
    "A": "#e4baff", "B": "#bbfffc", "C": "#addaff",
    "D": "#eaf4ff", "E": "#a8b6c8", "F": "#ff7f88",
}

TIER_BADGE_TEXT: dict[str, str] = {
    "SSS": "#081725", "SS": "#1d1029", "S": "#2b1b04",
    "A": "#ffffff", "B": "#061a22", "C": "#07182a",
    "D": "#101a25", "E": "#eef2f7", "F": "#fff1f4",
}

TIER_SYMBOLS: dict[str, str] = {
    "SSS": "✦", "SS": "◈", "S": "★", "A": "✧", "B": "◆",
    "C": "◇", "D": "▧", "E": "◉", "F": "⛧",
}

TIER_BORDER_ALPHA: dict[str, int] = {
    "SSS": 255, "SS": 250, "S": 250, "A": 244, "B": 240,
    "C": 235, "D": 224, "E": 188, "F": 194,
}

STATUS_COLORS: dict[str, tuple[str, str]] = {
    "watching": ("#163e4b", "#a5e9f5"),
    "completed": ("#1b3e2c", "#afe9c1"),
    "plan_to_watch": ("#1c3455", "#b5d5ff"),
    "on_hold": ("#4a3a1a", "#f7dd9a"),
    "dropped": ("#4b272d", "#ffbbc2"),
}

def application_stylesheet() -> str:
    """Return the single dark-glass stylesheet used by the desktop window.

    The stylesheet is built from the current design tokens and is intended
    to be applied to the whole application via QApplication.setStyleSheet.
    """
    return (
        "QWidget {\n"
        f"    color: {TEXT_PRIMARY};\n"
        "    font-size: 10pt;\n"
        "}\n"
        "QMainWindow, QDialog { background-color: " + BG_DEEP + "; }\n"
        "QWidget#centralWidget {\n"
        "    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,\n"
        f"        stop:0 {BG_DEEP}, stop:1 {BG_PANEL});\n"
        "    border: none;\n"
        "}\n"
        "QWidget#libraryPage, QStackedWidget#mainStack,\n"
        "QScrollArea#cardGrid, QScrollArea#overviewScroll, QWidget#gridHost,\n"
        "QWidget#qt_scrollarea_viewport { background: transparent; border: none; }\n"
        "#headerBar, #toolBar, #searchRow {\n"
        "    background-color: " + GLASS_SURFACE + ";\n"
        "    border-bottom: 1px solid rgba(72, 86, 106, 170);\n"
        "}\n"
        "QLabel#appIcon { color: " + ACCENT_VIOLET + "; font-size: 23px; font-weight: 700; }\n"
        "QLabel#appTitle { font-size: 22px; font-weight: bold; }\n"
        "QLabel#panelTitle, QLabel#settingsTitle { color: " + TEXT_PRIMARY + "; font-size: 16px; font-weight: 700; }\n"
        "QPushButton {\n"
        "    color: " + TEXT_PRIMARY + ";\n"
        "    background-color: rgba(27, 34, 47, 224);\n"
        "    border: 1px solid " + BORDER + ";\n"
        "    border-radius: 9px;\n"
        "    padding: 5px 10px;\n"
        "}\n"
        "QPushButton:hover { background-color: rgba(47, 58, 77, 238); border-color: " + BORDER_HOVER + "; }\n"
        "QPushButton:pressed { background-color: " + BG_SURFACE_HI + "; border-color: " + ACCENT_DIM + "; }\n"
        "QPushButton:disabled { color: " + TEXT_MUTED + "; background-color: rgba(20, 24, 32, 180); }\n"
        "QPushButton:focus, QLineEdit:focus, QComboBox:focus { border: 2px solid " + ACCENT_VIOLET + "; }\n"
        "QPushButton#navTab { background: transparent; border-color: transparent; color: " + TEXT_SECONDARY + "; padding: 5px 12px; }\n"
        "QPushButton#navTab:hover { background: rgba(255, 255, 255, 14); color: " + TEXT_PRIMARY + "; }\n"
        "QPushButton#navTab:checked {\n"
        "    color: " + ACCENT + "; background: rgba(163, 238, 226, 24);\n"
        "    border: 1px solid rgba(163, 238, 226, 90);\n"
        "}\n"
        "QPushButton#primaryButton {\n"
        "    color: " + TEXT_ON_ACCENT + "; background-color: " + ACCENT + ";\n"
        "    border: 1px solid " + ACCENT_DIM + "; font-weight: 700;\n"
        "}\n"
        "QPushButton#primaryButton:hover { background-color: #baf5ec; border-color: #c7fff5; }\n"
    )

class Theme(QObject):
    changed = Signal()
    def __init__(self) -> None:
        super().__init__()
        self.background = QColor(BG_DEEP)
        self.surface = QColor(BG_SURFACE)
        self.surface_elevated = QColor(BG_SURFACE_HI)
        self.surface_glass = QColor(GLASS_SURFACE)
        self.surface_highlight = QColor(BG_SURFACE_HI)
        self.text_primary = QColor(TEXT_PRIMARY)
        self.text_secondary = QColor(TEXT_SECONDARY)
        self.text_muted = QColor(TEXT_MUTED)
        self.text_on_accent = QColor(TEXT_ON_ACCENT)
        self.accent = QColor(ACCENT)
        self.accent_secondary = QColor(ACCENT_VIOLET)
        self.accent_glow = QColor(ACCENT_DEEP)
        self.border = QColor(BORDER)
        self.border_highlight = QColor(BORDER_HOVER)
        self.border_glass = QColor(BORDER_GLASS)
        self.success = QColor(SUCCESS)
        self.warning = QColor(WARNING)
        self.error = QColor(DANGER)
        self.shadow = QColor(0, 0, 0, 95)
        self._surface_red = BG_SURFACE[1:3]
        self._surface_green = BG_SURFACE[3:5]
        self._surface_blue = BG_SURFACE[5:7]
        self._accent_red = ACCENT[1:3]
        self._accent_green = ACCENT[3:5]
        self._accent_blue = ACCENT[5:7]
        self._accent_pink = ACCENT_PINK
        self._on_theme_initialised()
    def _on_theme_initialised(self) -> None:
        self.changed.emit()
    @property
    def surface_red(self) -> int:
        return int(self._surface_red, 16)
    @property
    def surface_green(self) -> int:
        return int(self._surface_green, 16)
    @property
    def surface_blue(self) -> int:
        return int(self._surface_blue, 16)
    @property
    def accent_red(self) -> int:
        return int(self._accent_red, 16)
    @property
    def accent_green(self) -> int:
        return int(self._accent_green, 16)
    @property
    def accent_blue(self) -> int:
        return int(self._accent_blue, 16)
    @property
    def accent_pink(self) -> QColor:
        return QColor(self._accent_pink.lstrip("#"), 16)
    def _blend(self, c1: QColor, c2: QColor, t: float) -> QColor:
        return QColor(round(_lerp(c1.red(), c2.red(), t)), round(_lerp(c1.green(), c2.green(), t)), round(_lerp(c1.blue(), c2.blue(), t)), round(_lerp(c1.alpha(), c2.alpha(), t)))
    def gradient_body(self, top, bottom, blend: float = 0.0) -> QLinearGradient:
        top_c = self._blend(QColor(255, 255, 255, 34 + int(22 * blend)), QColor(150, 245, 232, 135), blend)
        mid_c = self._blend(QColor(30, 40, 72, 145 + int(35 * blend)), QColor(68, 128, 152, 185), blend)
        bot_c = self._blend(QColor(15, 21, 40, 185), QColor(56, 52, 118, 210), blend)
        grad = QLinearGradient(QPointF(0, 0), QPointF(0, 1))
        grad.setColorAt(0.0, top_c)
        grad.setColorAt(0.24, self._blend(QColor(255, 255, 255, 18 + int(18 * blend)), QColor(167, 139, 250, 85), blend))
        grad.setColorAt(0.58, mid_c)
        grad.setColorAt(1.0, bot_c)
        return grad
    def refresh(self) -> None:
        self.background = QColor(BG_DEEP)
        self.surface = QColor(BG_SURFACE)
        self.surface_elevated = QColor(BG_SURFACE_HI)
        self.surface_glass = QColor(GLASS_SURFACE)
        self.surface_highlight = QColor(BG_SURFACE_HI)
        self.text_primary = QColor(TEXT_PRIMARY)
        self.text_secondary = QColor(TEXT_SECONDARY)
        self.text_muted = QColor(TEXT_MUTED)
        self.text_on_accent = QColor(TEXT_ON_ACCENT)
        self.accent = QColor(ACCENT)
        self.accent_secondary = QColor(ACCENT_VIOLET)
        self.accent_glow = QColor(ACCENT_DEEP)
        self.border = QColor(BORDER)
        self.border_highlight = QColor(BORDER_HOVER)
        self.border_glass = QColor(BORDER_GLASS)
        self.success = QColor(SUCCESS)
        self.warning = QColor(WARNING)
        self.error = QColor(DANGER)
        self.shadow = QColor(0, 0, 0, 95)
        self.changed.emit()


def apply_theme(theme_id: str, palette: dict[str, str]) -> Theme:
    """Apply a named theme from a palette dictionary.

    This is the single entry point for theme switching.  It updates the
    global Theme instance with the palette values, then emits the
    :attr:`changed` signal so every subscribed custom widget refreshes
    its cached colors and repaints.
    """
    t = get_theme()
    t.background = QColor(palette.get("bg", BG_DEEP))
    t.surface = QColor(palette.get("surface", BG_SURFACE))
    t.surface_elevated = QColor(palette.get("surface_hi", BG_SURFACE_HI))
    t.surface_glass = QColor(palette.get("glass", GLASS_SURFACE))
    t.surface_highlight = QColor(palette.get("surface_hi", BG_SURFACE_HI))
    t.text_primary = QColor(palette.get("text", TEXT_PRIMARY))
    t.text_secondary = QColor(palette.get("secondary", TEXT_SECONDARY))
    t.text_muted = QColor(palette.get("muted", TEXT_MUTED))
    t.text_on_accent = QColor(palette.get("text_on_accent", TEXT_ON_ACCENT))
    t.accent = QColor(palette.get("accent", ACCENT))
    t.accent_secondary = QColor(palette.get("secondary", ACCENT_VIOLET))
    t.accent_glow = QColor(palette.get("accent_deep", ACCENT_DEEP))
    t.border = QColor(palette.get("border", BORDER))
    t.border_highlight = QColor(palette.get("border_hover", BORDER_HOVER))
    t.border_glass = QColor(palette.get("border_glass", BORDER_GLASS))
    t.success = QColor(SUCCESS)
    t.warning = QColor(WARNING)
    t.error = QColor(DANGER)
    t.shadow = QColor(0, 0, 0, 95)
    t.changed.emit()
    return t

_theme_instance = Theme()

def get_theme() -> Theme:
    return _theme_instance

def set_theme(*, theme_id=None, background=None, surface=None, text_primary=None, accent=None, border=None) -> Theme:
    theme = get_theme()
    if background is not None:
        theme.background = QColor(background)
    if surface is not None:
        theme.surface = QColor(surface)
    if text_primary is not None:
        theme.text_primary = QColor(text_primary)
    if accent is not None:
        theme.accent = QColor(accent)
    if border is not None:
        theme.border = QColor(border)
    theme.changed.emit()
    return theme

from animevault.ui.theme import *  # noqa: F401,F403

def tier_color(tier: str | None) -> str:
    """Return the fixed colour for a content tier."""
    return TIER_COLORS.get((tier or "").upper(), TEXT_MUTED)


def tier_secondary_color(tier: str | None) -> str:
    """Return the secondary frame colour for a content tier."""
    return TIER_SECONDARY_COLORS.get((tier or "").upper(), BORDER_GLASS)


def status_colors(status: str) -> tuple[str, str]:
    """Return the (background, foreground) colour pair for a status."""
    return STATUS_COLORS.get(status, ("#1f2937", TEXT_SECONDARY))


def tier_badge_style(tier: str | None) -> str:
    """QSS for a tier badge; unassigned gets a muted outline."""
    if not tier:
        return (
            f"background:transparent; border:1px solid {BORDER_HOVER};"
            f" color:{TEXT_MUTED}; border-radius:9px;"
            " padding:1px 8px; font-size: 10pt; font-weight:700;"
        )
    key = tier.strip().upper()
    c = tier_color(key)
    secondary = tier_secondary_color(key)
    tertiary = TIER_TERTIARY_COLORS.get(key, BORDER_GLASS)
    foreground = TIER_BADGE_TEXT.get(key, TEXT_PRIMARY)
    return (
        f"background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 {c},"
        f"stop:0.56 {secondary},stop:1 {tertiary}); color:{foreground};"
        f" border:1px solid {tertiary}; border-radius:9px;"
        " padding:1px 8px; font-size:10pt; font-weight:700;"
    )


def status_badge_style(status: str) -> str:
    bg, fg = status_colors(status)
    return (
        f"background:{bg}; color:{fg}; border-radius:9px;"
        "padding:1px 8px; font-size: 10pt; font-weight:600;"
    )

# ── Accessibility & appearance preferences (QSettings-backed) ───────────
# Retained from the old manager.  These are user preferences, NOT themes:
# they survive theme retirement and keep Reduce Effects + Liquid Glass working.

def _settings(app: QObject | None) -> QSettings:
    if app is None:
        app = QApplication.instance()
    return QSettings("AnimeVault", "AnimeVault")

def reduce_effects(app: QObject | None = None) -> bool:
    s = _settings(app)
    return s.value("appear/reduceEffects", False, type=bool)

def set_reduce_effects(value: bool, app: QObject | None = None) -> None:
    s = _settings(app)
    s.setValue("appear/reduceEffects", value)

def liquid_glass(app: QObject | None = None) -> bool:
    s = _settings(app)
    return s.value("appear/liquidGlass", True, type=bool)

def set_liquid_glass(value: bool, app: QObject | None = None) -> None:
    s = _settings(app)
    s.setValue("appear/liquidGlass", value)

def application_stylesheet_for_preferences(colors: dict[str, str] | None = None) -> str:
    """Apply the selected appearance palette to all native Qt widgets.

    The stylesheet is built from the current design tokens, then the
    supplied *colors* dictionary is substituted into the placeholders
    (e.g. ``{BG_DEEP}``, ``{ACCENT}``) so that the palette can be
    changed at runtime without regenerating the stylesheet from scratch.
    """
    qss = application_stylesheet()
    if not colors:
        return qss
    substitutions = {
        BG_DEEP: colors.get("bg", BG_DEEP),
        BG_SURFACE: colors.get("surface", BG_SURFACE),
        BG_SURFACE_HI: colors.get("surface", BG_SURFACE_HI),
        BG_INPUT: colors.get("surface", BG_INPUT),
        ACCENT: colors.get("accent", ACCENT),
        ACCENT_DIM: colors.get("accent", ACCENT_DIM),
        ACCENT_DEEP: colors.get("accent", ACCENT_DEEP),
        ACCENT_VIOLET: colors.get("secondary", ACCENT_VIOLET),
        ACCENT_VIOLET_DIM: colors.get("secondary", ACCENT_VIOLET_DIM),
        TEXT_PRIMARY: colors.get("text", TEXT_PRIMARY),
    }
    for old, new in substitutions.items():
        qss = qss.replace(old, new)
    # Ensure clear focus states are preserved with the current palette.
    qss = qss.replace(
        "QWidget:focus { outline: none; }",
        "QPushButton:focus, QLineEdit:focus, QTextEdit:focus { outline: 2px solid " + ACCENT + "; outline-offset: 1px; }",
    )
    return qss
__all__ = ['get_theme', 'apply_theme', 'theme', 'Theme', 'application_stylesheet', 'application_stylesheet_for_preferences', 'liquid_glass', 'set_liquid_glass']
