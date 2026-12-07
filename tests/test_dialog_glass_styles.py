"""Visual style contracts for Midnight dialog styling.

The old Bubble Liquid Glass treatment was removed from modal dialogs.  These
tests guard the new flat surface contract and the Add Media dialog object
names/state used by the Python handlers.
"""

from __future__ import annotations

import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QLabel, QProgressDialog

from animevault.media_types import MEDIA_ANIME
from animevault.ui.add_media_dialog import AddMediaDialog
from animevault.ui.liquid_dialog_styles import style_bulk_progress_dialog


def test_add_media_uses_midnight_dialog_and_natural_search_prompt():
    app = QApplication.instance() or QApplication([])
    dialog = AddMediaDialog(MEDIA_ANIME)
    assert dialog.objectName() == "AnimeVaultAddMediaDialog"
    hint = dialog.findChild(QLabel, "AddMediaHint")
    assert hint is not None
    assert "describe the story" in hint.text()
    assert dialog._results.objectName() == "AddMediaResults"
    assert "qradialgradient" not in dialog.styleSheet()
    assert "qlineargradient" not in dialog.styleSheet()
    assert "#7ee8d0" in dialog.styleSheet()
    dialog.close()
    app.processEvents()


def test_fetching_progress_dialog_uses_midnight_styles():
    app = QApplication.instance() or QApplication([])
    dialog = QProgressDialog("Fetching…", "Cancel", 0, 100)
    style_bulk_progress_dialog(dialog)
    assert dialog.objectName() == "AnimeVaultLiquidProgressDialog"
    assert dialog.minimumWidth() >= 760
    assert "qradialgradient" not in dialog.styleSheet()
    assert "qlineargradient" not in dialog.styleSheet()
    assert "#7ee8d0" in dialog.styleSheet()
    dialog.close()
    app.processEvents()
