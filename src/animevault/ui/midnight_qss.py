"""AnimeVault Midnight design tokens and native Qt QSS.

The React side uses ``midnight.css`` (src/animevault/ui/web/src/midnight.css)
with the same values.  Keep the two files in sync; tests/test_midnight_tokens.py
checks the token values.

Structural tokens are intentionally separate from the user's colour palette.
The Qt dialogs use the Midnight values directly because Qt QSS does not support
CSS custom properties; the app-level palette is still applied by theme.py to
widgets that do not have an explicit per-widget stylesheet.
"""

from __future__ import annotations

from typing import Final

MIDNIGHT: Final[dict[str, str]] = {
    # surfaces / structure
    "bg": "#0b1020",
    "bg_alt": "#0e1420",
    "surface": "#131a2e",
    "surface_alt": "#182238",
    "border": "#2b3446",
    "border_strong": "#3d4a61",
    # text
    "text": "#e8eef9",
    "muted": "#9fb0c8",
    # restrained accents
    "accent": "#7ee8d0",
    "accent_dim": "#5fb6aa",
    "secondary": "#b79cf5",
    # status
    "danger": "#ff9ca8",
    "success": "#a7e7b6",
    "warning": "#f6db95",
    # radius
    "radius_sm": "6px",
    "radius_md": "8px",
    "radius_lg": "12px",
    # spacing
    "space_1": "4px",
    "space_2": "8px",
    "space_3": "12px",
    "space_4": "16px",
    "space_5": "24px",
    "space_6": "32px",
}


ADD_MEDIA_DIALOG_QSS = f"""
QDialog#AnimeVaultAddMediaDialog {{
    color: {MIDNIGHT['text']};
    background-color: {MIDNIGHT['bg']};
    border: 1px solid {MIDNIGHT['border']};
    border-radius: {MIDNIGHT['radius_lg']};
}}
QDialog#AnimeVaultAddMediaDialog QTabWidget::pane {{
    background-color: {MIDNIGHT['surface']};
    border: 1px solid {MIDNIGHT['border']};
    border-radius: {MIDNIGHT['radius_md']};
    top: -1px;
    padding: 12px;
}}
QDialog#AnimeVaultAddMediaDialog QTabBar::tab {{
    color: {MIDNIGHT['muted']};
    background-color: {MIDNIGHT['surface_alt']};
    border: 1px solid {MIDNIGHT['border']};
    border-bottom: 1px solid {MIDNIGHT['border']};
    border-top-left-radius: {MIDNIGHT['radius_md']};
    border-top-right-radius: {MIDNIGHT['radius_md']};
    padding: 8px 16px;
    min-width: 88px;
    min-height: 22px;
    margin-right: 4px;
    font-size: 10pt;
    font-weight: 600;
}}
QDialog#AnimeVaultAddMediaDialog QTabBar::tab:hover {{
    color: {MIDNIGHT['text']};
    background-color: #22304a;
    border-color: {MIDNIGHT['border_strong']};
}}
QDialog#AnimeVaultAddMediaDialog QTabBar::tab:selected {{
    color: {MIDNIGHT['bg']};
    background-color: {MIDNIGHT['accent']};
    border: 1px solid {MIDNIGHT['accent']};
}}
QDialog#AnimeVaultAddMediaDialog QLabel {{
    color: {MIDNIGHT['text']};
    background: transparent;
}}
QDialog#AnimeVaultAddMediaDialog QLabel#AddMediaHint {{
    color: {MIDNIGHT['muted']};
    font-size: 10pt;
    font-weight: 600;
    padding: 4px 2px 7px 2px;
}}
QDialog#AnimeVaultAddMediaDialog QLabel#AddMediaStatus {{
    color: {MIDNIGHT['text']};
    background-color: {MIDNIGHT['bg_alt']};
    border: 1px solid {MIDNIGHT['border']};
    border-radius: {MIDNIGHT['radius_md']};
    padding: 6px 9px;
}}
QDialog#AnimeVaultAddMediaDialog QLineEdit,
QDialog#AnimeVaultAddMediaDialog QSpinBox,
QDialog#AnimeVaultAddMediaDialog QComboBox,
QDialog#AnimeVaultAddMediaDialog QTextEdit {{
    color: {MIDNIGHT['text']};
    background-color: {MIDNIGHT['bg_alt']};
    border: 1px solid {MIDNIGHT['border']};
    border-radius: {MIDNIGHT['radius_md']};
    padding: 8px 10px;
    min-height: 22px;
    selection-background-color: rgba(126, 232, 208, 195);
    selection-color: {MIDNIGHT['bg']};
}}
QDialog#AnimeVaultAddMediaDialog QLineEdit:focus,
QDialog#AnimeVaultAddMediaDialog QSpinBox:focus,
QDialog#AnimeVaultAddMediaDialog QComboBox:focus,
QDialog#AnimeVaultAddMediaDialog QTextEdit:focus {{
    border: 1px solid {MIDNIGHT['accent']};
    background-color: {MIDNIGHT['surface_alt']};
}}
QDialog#AnimeVaultAddMediaDialog QComboBox::drop-down {{ border: 0; width: 26px; }}
QDialog#AnimeVaultAddMediaDialog QComboBox QAbstractItemView {{
    color: {MIDNIGHT['text']};
    background-color: {MIDNIGHT['surface']};
    border: 1px solid {MIDNIGHT['border']};
    selection-background-color: rgba(126, 232, 208, 190);
    selection-color: {MIDNIGHT['bg']};
    outline: none;
    padding: 4px;
}}
QDialog#AnimeVaultAddMediaDialog QListWidget#AddMediaResults {{
    color: {MIDNIGHT['text']};
    background-color: {MIDNIGHT['surface']};
    border: 1px solid {MIDNIGHT['border']};
    border-radius: {MIDNIGHT['radius_md']};
    padding: 6px;
    outline: none;
}}
QDialog#AnimeVaultAddMediaDialog QListWidget#AddMediaResults::item {{
    color: {MIDNIGHT['text']};
    background-color: rgba(255, 255, 255, 28);
    border: 1px solid {MIDNIGHT['border']};
    border-radius: {MIDNIGHT['radius_sm']};
    padding: 10px 12px;
    margin: 3px 2px;
    min-height: 40px;
}}
QDialog#AnimeVaultAddMediaDialog QListWidget#AddMediaResults::item:hover {{
    background-color: rgba(126, 232, 208, 58);
    border-color: rgba(126, 232, 208, 180);
}}
QDialog#AnimeVaultAddMediaDialog QListWidget#AddMediaResults::item:selected {{
    color: {MIDNIGHT['text']};
    background-color: rgba(126, 232, 208, 72);
    border: 1px solid {MIDNIGHT['accent']};
}}
QDialog#AnimeVaultAddMediaDialog QCheckBox {{
    color: {MIDNIGHT['text']};
    spacing: 8px;
    padding: 4px 2px;
}}
QDialog#AnimeVaultAddMediaDialog QCheckBox::indicator {{
    width: 18px;
    height: 18px;
    border-radius: 4px;
    border: 1px solid {MIDNIGHT['border_strong']};
    background-color: {MIDNIGHT['bg_alt']};
}}
QDialog#AnimeVaultAddMediaDialog QCheckBox::indicator:checked {{
    border: 1px solid {MIDNIGHT['accent']};
    background-color: {MIDNIGHT['accent']};
}}
QDialog#AnimeVaultAddMediaDialog QPushButton {{
    color: {MIDNIGHT['text']};
    background-color: #1d2739;
    border: 1px solid {MIDNIGHT['border_strong']};
    border-radius: {MIDNIGHT['radius_md']};
    padding: 8px 16px;
    min-height: 22px;
    font-weight: 600;
}}
QDialog#AnimeVaultAddMediaDialog QPushButton:hover {{
    color: {MIDNIGHT['text']};
    background-color: #26324a;
    border-color: {MIDNIGHT['border_strong']};
}}
QDialog#AnimeVaultAddMediaDialog QPushButton:pressed {{ background-color: #2c3b57; }}
QDialog#AnimeVaultAddMediaDialog QPushButton:disabled {{
    color: {MIDNIGHT['muted']};
    background-color: #171e2c;
    border-color: {MIDNIGHT['border']};
}}
QDialog#AnimeVaultAddMediaDialog QPushButton#primaryButton,
QDialog#AnimeVaultAddMediaDialog QPushButton#addSelectedButton {{
    color: {MIDNIGHT['bg']};
    background-color: {MIDNIGHT['accent']};
    border: 1px solid {MIDNIGHT['accent_dim']};
    border-radius: {MIDNIGHT['radius_md']};
    font-weight: 800;
}}
QDialog#AnimeVaultAddMediaDialog QPushButton#primaryButton:hover,
QDialog#AnimeVaultAddMediaDialog QPushButton#addSelectedButton:hover {{
    color: {MIDNIGHT['bg']};
    background-color: #9af4e8;
    border-color: #b6fff2;
}}
QDialog#AnimeVaultAddMediaDialog QDialogButtonBox QPushButton {{ min-width: 86px; min-height: 28px; }}
QDialog#AnimeVaultAddMediaDialog QScrollBar:vertical {{
    width: 9px;
    background: transparent;
    margin: 3px;
    border-radius: 4px;
}}
QDialog#AnimeVaultAddMediaDialog QScrollBar::handle:vertical {{
    background-color: {MIDNIGHT['border_strong']};
    border-radius: 4px;
    min-height: 28px;
}}
QDialog#AnimeVaultAddMediaDialog QScrollBar::handle:vertical:hover {{ background-color: {MIDNIGHT['accent_dim']}; }}
QDialog#AnimeVaultAddMediaDialog QScrollBar::add-line:vertical,
QDialog#AnimeVaultAddMediaDialog QScrollBar::sub-line:vertical {{ height: 0; }}
"""

BULK_PROGRESS_DIALOG_QSS = f"""
QProgressDialog#AnimeVaultLiquidProgressDialog {{
    color: {MIDNIGHT['text']};
    background-color: {MIDNIGHT['bg']};
    border: 1px solid {MIDNIGHT['border']};
    border-radius: {MIDNIGHT['radius_lg']};
}}
QProgressDialog#AnimeVaultLiquidProgressDialog QLabel#AnimeVaultProgressLabel {{
    color: {MIDNIGHT['text']};
    background-color: {MIDNIGHT['surface']};
    border: 1px solid {MIDNIGHT['border']};
    border-radius: {MIDNIGHT['radius_md']};
    padding: 12px 14px;
    min-height: 65px;
    font-size: 10pt;
}}
QProgressDialog#AnimeVaultLiquidProgressDialog QProgressBar#AnimeVaultProgressBar {{
    color: {MIDNIGHT['text']};
    background-color: {MIDNIGHT['bg_alt']};
    border: 1px solid {MIDNIGHT['border']};
    border-radius: {MIDNIGHT['radius_sm']};
    min-height: 16px;
    max-height: 16px;
    text-align: center;
    padding: 1px;
    font-size: 8pt;
    font-weight: 700;
}}
QProgressDialog#AnimeVaultLiquidProgressDialog QProgressBar#AnimeVaultProgressBar::chunk {{
    border-radius: {MIDNIGHT['radius_sm']};
    background-color: {MIDNIGHT['accent']};
}}
QProgressDialog#AnimeVaultLiquidProgressDialog QPushButton#AnimeVaultProgressCancel {{
    color: {MIDNIGHT['text']};
    background-color: #1d2739;
    border: 1px solid {MIDNIGHT['border_strong']};
    border-radius: {MIDNIGHT['radius_md']};
    padding: 8px 21px;
    min-height: 24px;
    font-weight: 700;
}}
QProgressDialog#AnimeVaultLiquidProgressDialog QPushButton#AnimeVaultProgressCancel:hover {{
    background-color: #26324a;
    border-color: {MIDNIGHT['border_strong']};
}}
"""


def assert_midnight_no_glass_qss(qss: str) -> None:
    """Fail loudly if a Midnight dialog QSS regresses to the old look."""
    lowered = qss.lower()
    for forbidden in ("qradialgradient", "qlineargradient", "backdrop-filter", "backdropblur", "glossy"):
        if forbidden in lowered:
            raise AssertionError(f"Midnight QSS contains forbidden glass token: {forbidden}")