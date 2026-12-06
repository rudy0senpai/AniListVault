"""Batch addition and compatibility tests for AddMediaDialog."""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication, QMessageBox

from animevault.media_types import MEDIA_ANIME, MEDIA_MANGA, MEDIA_MANHWA, MEDIA_MANHUA
from animevault.models.anime import Anime
from animevault.models.literature import Literature
from animevault.services.providers.base import AnimeMetadata
from animevault.services.providers.literature import LiteratureMetadata
from animevault.ui.add_media_dialog import AddMediaDialog


@pytest.fixture(scope="module")
def qt_app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def quiet_batch_message(monkeypatch):
    messages = []
    monkeypatch.setattr(
        QMessageBox,
        "information",
        lambda *args: messages.append(args[-1]),
    )
    return messages


def _select_results(dialog, metadata):
    if dialog._literature:
        dialog._on_literature_results(metadata)
    else:
        dialog._on_anime_results(metadata)
    for row in range(dialog._results.count()):
        dialog._results.item(row).setSelected(True)


def test_anime_batch_add_keeps_dialog_open_and_exposes_saved_items(
    qt_app, isolated_database, quiet_batch_message
):
    dialog = AddMediaDialog(MEDIA_ANIME)
    results = [
        AnimeMetadata(title="First Series", anilist_id=101),
        AnimeMetadata(title="Second Series", anilist_id=102),
    ]
    _select_results(dialog, results)

    assert dialog._results.selectionMode() == dialog._results.SelectionMode.ExtendedSelection
    assert dialog._add_selected_button.text() == "Add Selected (2)"
    assert dialog._add_selected_button.isEnabled()

    dialog.show()
    dialog._add_selected_button.click()
    qt_app.processEvents()

    assert dialog.isVisible()
    assert dialog._results.count() == 2
    assert dialog._results.selectedItems() == []
    assert dialog._add_selected_button.text() == "Add Selected (0)"
    assert [item.title for item in dialog.result_items] == [
        "First Series",
        "Second Series",
    ]
    assert dialog.result_item.title == "Second Series"
    assert len(Anime.all()) == 2
    assert "Successfully added: 2" in quiet_batch_message[-1]
    dialog.close()
    qt_app.processEvents()
    assert dialog.result() == dialog.DialogCode.Accepted


@pytest.mark.parametrize(
    "category", [MEDIA_MANGA, MEDIA_MANHWA, MEDIA_MANHUA]
)
def test_literature_batch_add_persists_current_category(
    qt_app, isolated_database, category, quiet_batch_message
):
    dialog = AddMediaDialog(category)
    _select_results(
        dialog,
        [
            LiteratureMetadata(
                title=f"{category} work one", anilist_id=200 + len(category)
            ),
            LiteratureMetadata(
                title=f"{category} work two", anilist_id=300 + len(category)
            ),
        ],
    )

    dialog._add_selected_candidates()

    assert len(dialog.result_items) == 2
    assert {item.category for item in Literature.all()} == {category}
    assert {item.category for item in dialog.result_items} == {category}


def test_batch_duplicate_checks_provider_ids_and_exact_titles(
    qt_app, isolated_database, quiet_batch_message
):
    Anime(
        id=None, title="Provider Duplicate", anilist_id=401
    ).save()
    Anime(id=None, title="Exact Title Duplicate").save()
    dialog = AddMediaDialog(MEDIA_ANIME)
    _select_results(
        dialog,
        [
            AnimeMetadata(title="Different candidate title", anilist_id=401),
            AnimeMetadata(title="Exact Title Duplicate"),
        ],
    )

    dialog._add_selected_candidates()

    assert len(Anime.all()) == 2
    assert dialog.result_items == []
    assert "Already existed / skipped: 2" in quiet_batch_message[-1]
    assert "Failed: 0" in quiet_batch_message[-1]


def test_batch_does_not_insert_same_title_twice(
    qt_app, isolated_database, quiet_batch_message
):
    dialog = AddMediaDialog(MEDIA_ANIME)
    _select_results(
        dialog,
        [
            AnimeMetadata(title="Same Work", anilist_id=501),
            AnimeMetadata(title="same work", anilist_id=502),
        ],
    )

    dialog._add_selected_candidates()

    assert len(Anime.all()) == 1
    assert len(dialog.result_items) == 1
    assert "Successfully added: 1" in quiet_batch_message[-1]
    assert "Already existed / skipped: 1" in quiet_batch_message[-1]


def test_batch_continues_after_individual_save_failure(
    qt_app, isolated_database, quiet_batch_message, monkeypatch
):
    Anime(id=None, title="Already in library").save()
    dialog = AddMediaDialog(MEDIA_ANIME)
    _select_results(
        dialog,
        [
            AnimeMetadata(title="Saved despite failure", anilist_id=601),
            AnimeMetadata(title="Already in library"),
            AnimeMetadata(title="Fails", anilist_id=603),
        ],
    )
    save_metadata = dialog._save_from_metadata

    def save_with_one_failure(meta):
        if meta.best_title() == "Fails":
            raise RuntimeError("controlled save failure")
        return save_metadata(meta)

    monkeypatch.setattr(dialog, "_save_from_metadata", save_with_one_failure)
    dialog._add_selected_candidates()

    assert [item.title for item in dialog.result_items] == [
        "Saved despite failure"
    ]
    assert len(Anime.all()) == 2
    assert "Successfully added: 1" in quiet_batch_message[-1]
    assert "Already existed / skipped: 1" in quiet_batch_message[-1]
    assert "Failed: 1" in quiet_batch_message[-1]


def test_single_double_click_addition_still_closes_dialog(
    qt_app, isolated_database
):
    dialog = AddMediaDialog(MEDIA_ANIME)
    _select_results(dialog, [AnimeMetadata(title="Double Clicked", anilist_id=701)])
    result = dialog._results.item(0)
    dialog._results.setCurrentItem(result)

    dialog._results.itemDoubleClicked.emit(result)

    assert dialog.result() == dialog.DialogCode.Accepted
    assert dialog.result_item.title == "Double Clicked"
    assert len(dialog.result_items) == 1


def test_single_selected_result_still_saves_with_ok(
    qt_app, isolated_database
):
    dialog = AddMediaDialog(MEDIA_ANIME)
    _select_results(dialog, [AnimeMetadata(title="OK Selected", anilist_id=702)])
    dialog._results.setCurrentRow(0)

    dialog._on_save()

    assert dialog.result() == dialog.DialogCode.Accepted
    assert Anime.find_by_title("OK Selected") is not None


def test_manual_entry_and_edit_existing_record_remain_functional(
    qt_app, isolated_database
):
    manual = AddMediaDialog(MEDIA_ANIME)
    manual._title_edit.setText("Manual Entry")
    manual._episodes_spin.setValue(12)
    manual._on_save()
    assert manual.result() == manual.DialogCode.Accepted
    assert Anime.find_by_title("Manual Entry").episodes == 12

    existing = Anime.create(title="Record to edit", episodes=8)
    edit = AddMediaDialog(MEDIA_ANIME, existing=existing)
    edit._episodes_spin.setValue(10)
    edit._on_save()
    assert edit.result() == edit.DialogCode.Accepted
    assert Anime.find_by_title("Record to edit").episodes == 10


def test_cancel_without_saved_items_is_rejected(qt_app, isolated_database):
    dialog = AddMediaDialog()
    dialog.reject()
    assert dialog.result() == dialog.DialogCode.Rejected


def test_enter_in_search_field_submits_search_without_triggering_manual_ok(
    qt_app, isolated_database, monkeypatch
):
    from PySide6.QtCore import QObject, Signal, Qt
    from PySide6.QtTest import QTest
    from animevault.ui import workers

    queries = []
    warnings = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: warnings.append(args[-1]))

    class FakeSearchWorker(QObject):
        results_ready = Signal(list)
        search_error = Signal(str)
        finished = Signal()

        def __init__(self, query, parent=None):
            super().__init__(parent)
            queries.append(query)

        def start(self):
            self.results_ready.emit([AnimeMetadata(title="Pokemon", anilist_id=711)])
            self.finished.emit()

        def wait(self):
            return True

        def isRunning(self):
            return False

    monkeypatch.setattr(workers, "SearchWorker", FakeSearchWorker)
    dialog = AddMediaDialog(MEDIA_ANIME)
    dialog.show()
    dialog._search_edit.setText("pokemon")
    QTest.keyClick(dialog._search_edit, Qt.Key.Key_Return)
    qt_app.processEvents()

    assert queries == ["pokemon"]
    assert warnings == []
    assert dialog.result() == 0
    assert dialog._tabs.currentIndex() == 0
    assert dialog._title_edit.text() == ""
    assert dialog._results.count() == 1
    assert dialog.isVisible()
    dialog.close()


def test_ok_button_is_not_default_for_search_enter(qt_app, isolated_database):
    dialog = AddMediaDialog(MEDIA_ANIME)
    ok = dialog._button_box.button(dialog._button_box.StandardButton.Ok)
    assert not ok.isDefault()
    assert not ok.autoDefault()


def test_literature_provider_lookup_can_be_category_aware_or_independent(
    isolated_database,
):
    manga = Literature.create(
        title="Provider ID in manga", category=MEDIA_MANGA, anilist_id=801
    )
    manhwa = Literature.create(
        title="Provider ID in manhwa",
        category=MEDIA_MANHWA,
        kitsu_id="kitsu-802",
    )

    assert Literature.find_by_provider_id(anilist_id=801) is not None
    assert Literature.find_by_provider_id(
        anilist_id=801, category="manga series"
    ).id == manga.id
    assert Literature.find_by_provider_id(
        anilist_id=801, category=MEDIA_MANHWA
    ) is None

    # The category condition must constrain every branch of the provider-ID OR.
    found = Literature.find_by_provider_id(
        anilist_id=801, kitsu_id="kitsu-802", category=MEDIA_MANHWA
    )
    assert found.id == manhwa.id


def test_literature_provider_ids_in_other_categories_do_not_block_addition(
    qt_app, isolated_database, quiet_batch_message
):
    Literature.create(
        title="Same provider work, manga", category=MEDIA_MANGA, anilist_id=901
    )
    dialog = AddMediaDialog(MEDIA_MANHWA)
    _select_results(
        dialog,
        [LiteratureMetadata(title="Same provider work, manhwa", anilist_id=901)],
    )

    dialog._add_selected_candidates()

    assert len(dialog.result_items) == 1
    assert Literature.find_by_title(
        "Same provider work, manhwa", category=MEDIA_MANHWA
    ) is not None

