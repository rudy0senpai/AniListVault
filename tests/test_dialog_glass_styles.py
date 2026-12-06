"""Visual style contracts for dialogs that use the Bubble Liquid Glass system."""

from __future__ import annotations

import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QLabel, QProgressDialog

from animevault.media_types import MEDIA_ANIME
from animevault.ui.add_media_dialog import AddMediaDialog
from animevault.ui.liquid_dialog_styles import style_bulk_progress_dialog


def test_add_media_uses_glass_components_and_natural_search_prompt():
    app = QApplication.instance() or QApplication([])
    dialog = AddMediaDialog(MEDIA_ANIME)
    assert dialog.objectName() == "AnimeVaultAddMediaDialog"
    hint = dialog.findChild(QLabel, "AddMediaHint")
    assert hint is not None
    assert "describe the story" in hint.text()
    assert dialog._results.objectName() == "AddMediaResults"
    dialog.close()
    app.processEvents()


def test_fetching_progress_dialog_uses_bubble_glass_styles():
    app = QApplication.instance() or QApplication([])
    dialog = QProgressDialog("Fetching…", "Cancel", 0, 100)
    style_bulk_progress_dialog(dialog)
    assert dialog.objectName() == "AnimeVaultLiquidProgressDialog"
    assert dialog.minimumWidth() >= 760
    assert "qradialgradient" in dialog.styleSheet()
    dialog.close()
    app.processEvents()
