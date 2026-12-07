"""Shared Midnight styling for AnimeVault modal dialogs.

This module is visual-only. The QSS implements the flat AnimeVault Midnight
direction (navy/slate surfaces, subtle borders, minimal shadows, restrained
cyan/teal/violet accents) instead of the old Bubble Liquid Glass treatment.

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

from animevault.ui.midnight_qss import (
    ADD_MEDIA_DIALOG_QSS,
    BULK_PROGRESS_DIALOG_QSS,
    assert_midnight_no_glass_qss,
)

assert_midnight_no_glass_qss(ADD_MEDIA_DIALOG_QSS)
assert_midnight_no_glass_qss(BULK_PROGRESS_DIALOG_QSS)


def style_add_media_dialog(dialog) -> None:
    """Apply Midnight styling to Add/Edit Anime and Literature dialogs."""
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
    """Apply Midnight styling to the enrichment progress dialog."""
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
