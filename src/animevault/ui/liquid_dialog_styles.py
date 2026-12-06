"""Shared Liquid Glass styling for AnimeVault modal dialogs.

Visual-only helpers. They do not alter dialog signals, worker lifecycles,
search behaviour, or media persistence.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QLabel,
    QListWidget,
    QProgressBar,
    QProgressDialog,
    QPushButton,
    QTabWidget,
)

ADD_MEDIA_DIALOG_QSS = """
QDialog#AnimeVaultAddMediaDialog {
    color: #EAF2FF;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
        stop:0 rgba(16, 29, 53, 250),
        stop:0.48 rgba(22, 29, 55, 248),
        stop:1 rgba(39, 25, 60, 250));
    border: 1px solid rgba(139, 211, 236, 165);
    border-top: 1px solid rgba(236, 251, 255, 220);
    border-radius: 22px;
}
QDialog#AnimeVaultAddMediaDialog QTabWidget::pane {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
        stop:0 rgba(37, 52, 83, 190), stop:1 rgba(25, 31, 59, 205));
    border: 1px solid rgba(145, 203, 231, 105);
    border-top: 1px solid rgba(220, 247, 255, 145);
    border-radius: 16px;
    top: -1px;
    padding: 12px;
}
QDialog#AnimeVaultAddMediaDialog QTabBar::tab {
    color: rgba(224, 237, 252, 205);
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 rgba(255,255,255,34), stop:0.35 rgba(91, 127, 169, 48),
        stop:1 rgba(17, 27, 50, 175));
    border: 1px solid rgba(151, 199, 228, 100);
    border-bottom-color: rgba(121, 163, 198, 60);
    border-top-left-radius: 12px;
    border-top-right-radius: 12px;
    padding: 9px 20px;
    min-width: 88px;
    min-height: 22px;
    margin-right: 5px;
    font-size: 10pt;
    font-weight: 600;
}
QDialog#AnimeVaultAddMediaDialog QTabBar::tab:hover {
    color: white;
    background: rgba(83, 164, 204, 95);
    border-color: rgba(154, 230, 247, 185);
}
QDialog#AnimeVaultAddMediaDialog QTabBar::tab:selected {
    color: #F4FCFF;
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 rgba(117, 210, 230, 125),
        stop:0.45 rgba(70, 132, 181, 135),
        stop:1 rgba(65, 74, 140, 160));
    border: 1px solid rgba(162, 239, 249, 225);
    border-bottom-color: rgba(113, 185, 222, 135);
}
QDialog#AnimeVaultAddMediaDialog QLabel {
    color: #E2EDFC;
    background: transparent;
}
QDialog#AnimeVaultAddMediaDialog QLabel#AddMediaHint {
    color: #A9DDF3;
    font-size: 10pt;
    font-weight: 600;
    padding: 4px 2px 7px 2px;
}
QDialog#AnimeVaultAddMediaDialog QLabel#AddMediaStatus {
    color: #B6CBE4;
    background: rgba(95, 139, 181, 28);
    border: 1px solid rgba(149, 192, 224, 52);
    border-radius: 9px;
    padding: 6px 9px;
}
QDialog#AnimeVaultAddMediaDialog QLineEdit,
QDialog#AnimeVaultAddMediaDialog QSpinBox,
QDialog#AnimeVaultAddMediaDialog QComboBox,
QDialog#AnimeVaultAddMediaDialog QTextEdit {
    color: #F2F7FF;
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 rgba(255,255,255,45), stop:0.14 rgba(112, 151, 192, 43),
        stop:1 rgba(9, 19, 39, 180));
    border: 1px solid rgba(155, 201, 229, 115);
    border-top-color: rgba(232, 249, 255, 155);
    border-radius: 11px;
    padding: 9px 12px;
    min-height: 22px;
    selection-background-color: rgba(72, 180, 216, 195);
    selection-color: white;
}
QDialog#AnimeVaultAddMediaDialog QLineEdit:focus,
QDialog#AnimeVaultAddMediaDialog QSpinBox:focus,
QDialog#AnimeVaultAddMediaDialog QComboBox:focus,
QDialog#AnimeVaultAddMediaDialog QTextEdit:focus {
    border: 1px solid rgba(111, 225, 243, 240);
    background: rgba(31, 57, 88, 205);
}
QDialog#AnimeVaultAddMediaDialog QComboBox::drop-down { border: 0; width: 28px; }
QDialog#AnimeVaultAddMediaDialog QComboBox QAbstractItemView {
    color: #EDF5FF;
    background: rgba(22, 34, 61, 250);
    border: 1px solid rgba(140, 207, 234, 185);
    selection-background-color: rgba(73, 148, 190, 215);
    selection-color: white;
    outline: none;
    padding: 5px;
}
QDialog#AnimeVaultAddMediaDialog QListWidget#AddMediaResults {
    color: #EDF5FF;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
        stop:0 rgba(10, 20, 42, 210), stop:1 rgba(29, 34, 66, 205));
    border: 1px solid rgba(143, 198, 226, 115);
    border-top-color: rgba(225, 248, 255, 145);
    border-radius: 13px;
    padding: 7px;
    outline: none;
}
QDialog#AnimeVaultAddMediaDialog QListWidget#AddMediaResults::item {
    color: #E8F1FD;
    background: rgba(94, 128, 169, 28);
    border: 1px solid rgba(157, 195, 224, 44);
    border-radius: 10px;
    padding: 11px 13px;
    margin: 4px 2px;
    min-height: 42px;
}
QDialog#AnimeVaultAddMediaDialog QListWidget#AddMediaResults::item:hover {
    background: rgba(84, 163, 204, 82);
    border: 1px solid rgba(137, 225, 244, 165);
}
QDialog#AnimeVaultAddMediaDialog QListWidget#AddMediaResults::item:selected {
    color: white;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 rgba(64, 164, 198, 165), stop:1 rgba(103, 102, 186, 155));
    border: 1px solid rgba(137, 238, 248, 235);
}
QDialog#AnimeVaultAddMediaDialog QCheckBox {
    color: #E8F2FF;
    spacing: 9px;
    padding: 5px 2px;
}
QDialog#AnimeVaultAddMediaDialog QCheckBox::indicator {
    width: 19px;
    height: 19px;
    border-radius: 6px;
    border: 1px solid rgba(169, 207, 231, 180);
    background: rgba(16, 29, 53, 195);
}
QDialog#AnimeVaultAddMediaDialog QCheckBox::indicator:checked {
    border: 1px solid rgba(171, 248, 247, 240);
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
        stop:0 #8AE9E3, stop:1 #6A9EDB);
}
QDialog#AnimeVaultAddMediaDialog QPushButton {
    color: #EAF4FF;
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 rgba(255,255,255,42), stop:0.2 rgba(100,137,174,65),
        stop:1 rgba(19,29,51,215));
    border: 1px solid rgba(158,200,226,125);
    border-top-color: rgba(233,248,255,170);
    border-radius: 12px;
    padding: 9px 18px;
    min-height: 22px;
    font-weight: 600;
}
QDialog#AnimeVaultAddMediaDialog QPushButton:hover {
    color: white;
    background: rgba(73,155,190,155);
    border-color: rgba(153,237,245,230);
}
QDialog#AnimeVaultAddMediaDialog QPushButton:pressed { background: rgba(50,112,151,215); }
QDialog#AnimeVaultAddMediaDialog QPushButton:disabled {
    color: rgba(195,211,231,110);
    background: rgba(26,34,52,155);
    border-color: rgba(143,169,194,58);
}
QDialog#AnimeVaultAddMediaDialog QPushButton#primaryButton,
QDialog#AnimeVaultAddMediaDialog QPushButton#addSelectedButton {
    color: #062A3A;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
        stop:0 #A7F3E8, stop:0.48 #6CD7D7, stop:1 #8B9FEF);
    border: 1px solid rgba(216,255,255,245);
    border-top-color: white;
    border-radius: 13px;
    font-weight: 800;
}
QDialog#AnimeVaultAddMediaDialog QPushButton#primaryButton:hover,
QDialog#AnimeVaultAddMediaDialog QPushButton#addSelectedButton:hover {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
        stop:0 #C6FFF5, stop:0.5 #83E9E3, stop:1 #ADB9FF);
}
QDialog#AnimeVaultAddMediaDialog QDialogButtonBox QPushButton { min-width: 86px; min-height: 28px; }
QDialog#AnimeVaultAddMediaDialog QScrollBar:vertical {
    width: 9px; background: rgba(7,14,29,80); margin: 3px; border-radius: 4px;
}
QDialog#AnimeVaultAddMediaDialog QScrollBar::handle:vertical {
    background: rgba(142,201,225,140); border-radius: 4px; min-height: 28px;
}
QDialog#AnimeVaultAddMediaDialog QScrollBar::handle:vertical:hover { background: rgba(123,226,235,205); }
QDialog#AnimeVaultAddMediaDialog QScrollBar::add-line:vertical,
QDialog#AnimeVaultAddMediaDialog QScrollBar::sub-line:vertical { height: 0; }
"""

BULK_PROGRESS_DIALOG_QSS = """
QProgressDialog#AnimeVaultLiquidProgressDialog {
    color: #EDF5FF;
    background: qradialgradient(cx:0.08, cy:0.02, radius:1.35, fx:0.08, fy:0.02,
        stop:0 rgba(88, 178, 207, 78), stop:0.44 rgba(27, 39, 68, 246),
        stop:1 rgba(28, 24, 55, 250));
    border: 1px solid rgba(143, 216, 236, 185);
    border-top: 1px solid rgba(239, 252, 255, 235);
    border-radius: 21px;
}
QProgressDialog#AnimeVaultLiquidProgressDialog QLabel#AnimeVaultProgressLabel {
    color: #E9F4FF;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
        stop:0 rgba(126, 220, 228, 45), stop:0.5 rgba(255,255,255,22),
        stop:1 rgba(174, 142, 239, 50));
    border: 1px solid rgba(153,205,228,88);
    border-radius: 13px;
    padding: 12px 14px;
    min-height: 65px;
    font-size: 10pt;
}
QProgressDialog#AnimeVaultLiquidProgressDialog QProgressBar#AnimeVaultProgressBar {
    color: #F4FBFF;
    background: rgba(7,16,32,210);
    border: 1px solid rgba(143,197,222,135);
    border-radius: 8px;
    min-height: 16px;
    max-height: 16px;
    text-align: center;
    padding: 1px;
    font-size: 8pt;
    font-weight: 700;
}
QProgressDialog#AnimeVaultLiquidProgressDialog QProgressBar#AnimeVaultProgressBar::chunk {
    border-radius: 6px;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 #68D8D1, stop:0.52 #7CC9EE, stop:1 #CE91F1);
}
QProgressDialog#AnimeVaultLiquidProgressDialog QPushButton#AnimeVaultProgressCancel {
    color: #F1F6FF;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
        stop:0 rgba(255,255,255,45), stop:0.25 rgba(96,137,180,100),
        stop:1 rgba(54,50,91,215));
    border: 1px solid rgba(153,209,233,170);
    border-top-color: rgba(239,252,255,220);
    border-radius: 13px;
    padding: 8px 21px;
    min-height: 24px;
    font-weight: 700;
}
QProgressDialog#AnimeVaultLiquidProgressDialog QPushButton#AnimeVaultProgressCancel:hover {
    background: rgba(81,158,194,185);
    border-color: rgba(165,245,249,245);
}
"""

def style_add_media_dialog(dialog) -> None:
    """Apply Liquid Glass styling to Add/Edit Anime and Literature dialogs."""
    dialog.setObjectName("AnimeVaultAddMediaDialog")
    dialog.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
    dialog.setStyleSheet(ADD_MEDIA_DIALOG_QSS)

    tabs = dialog.findChild(QTabWidget)
    if tabs is not None:
        tabs.setObjectName("AddMediaTabs")

    results = dialog.findChild(QListWidget)
    if results is not None:
        results.setObjectName("AddMediaResults")
        results.setAlternatingRowColors(False)

    for label in dialog.findChildren(QLabel):
        value = label.text().strip()
        if value.startswith("Enter just a title"):
            label.setObjectName("AddMediaHint")
        elif value.startswith(("Searching", "Search failed", "No results", "0 result")):
            label.setObjectName("AddMediaStatus")

    for button in dialog.findChildren(QPushButton):
        if button.text().startswith("Add Selected"):
            button.setObjectName("addSelectedButton")

def style_bulk_progress_dialog(dialog: QProgressDialog) -> None:
    """Apply Liquid Glass styling to the enrichment progress dialog."""
    dialog.setObjectName("AnimeVaultLiquidProgressDialog")
    dialog.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
    dialog.setMinimumWidth(max(dialog.minimumWidth(), 760))
    dialog.setStyleSheet(BULK_PROGRESS_DIALOG_QSS)

    label = dialog.findChild(QLabel)
    if label is not None:
        label.setObjectName("AnimeVaultProgressLabel")
        label.setWordWrap(True)
        label.setMinimumWidth(700)

    progress = dialog.findChild(QProgressBar)
    if progress is not None:
        progress.setObjectName("AnimeVaultProgressBar")
        progress.setTextVisible(True)
        progress.setMinimumHeight(18)

    cancel = dialog.findChild(QPushButton)
    if cancel is not None:
        cancel.setObjectName("AnimeVaultProgressCancel")
        cancel.setMinimumHeight(40)