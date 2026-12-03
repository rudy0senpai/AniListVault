from __future__ import annotations

import pytest

from animevault.media_types import MEDIA_MANGA, MEDIA_MANHUA, MEDIA_MANHWA
from animevault.models.anime import Anime
from animevault.models.literature import Literature
from animevault.services import bulk_edit_service
from animevault.services.bulk_edit_service import apply_bulk_edit
from animevault.ui.bulk_edit_dialog import BulkEditDialog


@pytest.fixture(scope="module")
def qt_app():
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


@pytest.mark.parametrize("category", [MEDIA_MANGA, MEDIA_MANHWA, MEDIA_MANHUA])
def test_bulk_status_update_persists_literature_category_and_personal_data(
    isolated_database, category
):
    item = Literature.create(
        title=f"Work {category}",
        category=category,
        status="watching",
        chapters_read=12,
        tier="S",
        notes="Keep this note",
    )

    result = apply_bulk_edit([item], "status", "completed")

    saved = Literature.find_by_id(item.id)
    assert len(result.updated) == 1
    assert result.failures == []
    assert saved is not None
    assert saved.category == category
    assert saved.status == "completed"
    assert saved.chapters_read == 12
    assert saved.tier == "S"
    assert saved.notes == "Keep this note"


def test_bulk_status_update_handles_anime_and_preserves_progress(isolated_database):
    item = Anime.create(
        title="Anime",
        status="watching",
        episodes=24,
        episodes_watched=9,
        tier="A",
    )

    result = apply_bulk_edit([item], "status", "completed")

    saved = Anime.find_by_id(item.id)
    assert len(result.updated) == 1
    assert result.failures == []
    assert saved is not None
    assert saved.status == "completed"
    assert saved.episodes_watched == 9
    assert saved.tier == "A"


def test_bulk_edit_dialog_uses_category_aware_labels(qt_app, isolated_database):
    anime = Anime.create(title="Anime", status="watching")
    manga = Literature.create(title="Manga", category=MEDIA_MANGA, status="watching")

    dialog = BulkEditDialog([anime, manga])

    labels = [
        dialog.value_combo.itemText(index)
        for index in range(dialog.value_combo.count())
    ]
    assert "Watching / Reading" in labels
    assert dialog.category_summary == "Anime: 1 · Manga: 1"
    dialog.close()


def test_duplicate_selection_is_processed_once_and_unchanged_is_reported(
    isolated_database,
):
    item = Anime.create(title="Duplicate", status="watching")

    result = apply_bulk_edit([item, item], "status", "completed")

    assert len(result.updated) == 1
    assert result.duplicate_count == 1
    assert result.unchanged == []
    assert Anime.find_by_id(item.id).status == "completed"

    unchanged = apply_bulk_edit([item], "status", "completed")
    assert unchanged.updated == []
    assert unchanged.unchanged == ["Duplicate"]


def test_one_record_failure_does_not_prevent_other_updates(
    isolated_database, monkeypatch
):
    failing = Anime.create(title="Failing", status="watching")
    succeeding = Anime.create(title="Succeeding", status="watching")
    original_load = bulk_edit_service._load_record

    def load_record(reference):
        if reference.id == failing.id:
            raise RuntimeError("simulated persistence lookup failure")
        return original_load(reference)

    monkeypatch.setattr(bulk_edit_service, "_load_record", load_record)

    result = apply_bulk_edit([failing, succeeding], "status", "completed")

    assert len(result.updated) == 1
    assert result.updated[0].id == succeeding.id
    assert len(result.failures) == 1
    assert "simulated persistence lookup failure" in result.failures[0].reason
    assert Anime.find_by_id(failing.id).status == "watching"
    assert Anime.find_by_id(succeeding.id).status == "completed"


def test_bulk_edit_main_window_applies_once_and_emits_one_library_refresh(
    qt_app, isolated_database, monkeypatch, tmp_path
):
    from PySide6.QtCore import QSettings
    from PySide6.QtWidgets import QMessageBox
    from animevault.ui.card_factory import anime_card
    from animevault.ui.main_window import MainWindow

    QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, str(tmp_path))
    item = Anime.create(title="Selected", status="watching", episodes=12, episodes_watched=4)
    window = MainWindow()
    window._web_view = None
    window._apply_cards([anime_card(item)])
    window._grid.cards[0].set_selected(True)

    def accept_completed(dialog):
        dialog.value_combo.setCurrentIndex(
            dialog.value_combo.findData("completed")
        )
        return dialog.DialogCode.Accepted

    monkeypatch.setattr(BulkEditDialog, "exec", accept_completed)
    monkeypatch.setattr(
        QMessageBox,
        "question",
        lambda *args, **kwargs: QMessageBox.StandardButton.Yes,
    )
    monkeypatch.setattr(QMessageBox, "exec", lambda self: QMessageBox.DialogCode.Accepted)
    refreshes = []
    window.library_changed.connect(lambda: refreshes.append(True))

    window._on_bulk_edit_selected()

    saved = Anime.find_by_id(item.id)
    assert saved.status == "completed"
    assert saved.episodes_watched == 4
    assert refreshes == [True]
    assert window._selected_records() == []
    window.close()
