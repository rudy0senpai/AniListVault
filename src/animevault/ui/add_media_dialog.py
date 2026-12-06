"""Add / Edit dialog for Anime and literature.

The primary workflow needs only a title: search a provider, pick a
candidate, and the metadata is fetched automatically.  Manual entry stays
available as a fallback, and the personal fields (status, tier, progress,
notes) are always editable.
"""

from __future__ import annotations

import logging
from typing import Optional

from PySide6.QtCore import Qt, Signal, QSettings
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from animevault.media_types import (
    CATEGORY_LABELS,
    MEDIA_ANIME,
    is_literature,
    status_labels,
)
from animevault.models.anime import VALID_STATUSES
from animevault.models.literature import Literature
from animevault.tiers import TIERS
from animevault.ui.theme import ACCENT, BG_SURFACE, TEXT_MUTED, TEXT_PRIMARY, TEXT_SECONDARY
from animevault.ui.settings_service import LocalizationService, should_auto_complete

logger = logging.getLogger(__name__)


class _SearchLineEdit(QLineEdit):
    """Search input that consumes Enter before QDialog can activate OK."""

    searchRequested = Signal()

    def keyPressEvent(self, event) -> None:
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.searchRequested.emit()
            event.accept()
            return
        super().keyPressEvent(event)


def _tier_combo(include_unassigned: bool = True) -> QComboBox:
    combo = QComboBox()
    if include_unassigned:
        combo.addItem("—", "")
    for tier in TIERS:
        combo.addItem(tier, tier)
    combo.setCurrentIndex(0)
    return combo


def _set_tier(combo: QComboBox, tier: Optional[str]) -> None:
    if not tier:
        combo.setCurrentIndex(0)
        return
    index = combo.findData(tier)
    combo.setCurrentIndex(index if index >= 0 else 0)


class AddMediaDialog(QDialog):
    """Search-driven add/edit dialog for any media category."""

    def __init__(self, category: str = MEDIA_ANIME, parent=None, existing=None) -> None:
        super().__init__(parent)
        self._category = category
        self._existing = existing
        self._literature = is_literature(category)
        language = getattr(getattr(parent, "_saved_settings", None), "language", {}).get("lang", "English")
        self._translations = LocalizationService.get_catalog(language)
        self._result_item = None
        self._result_items = []
        self._search_worker = None
        self._pending_done_code = None

        self.setWindowTitle(f"{self._tr('Edit' if existing else 'Add')} {self._tr(CATEGORY_LABELS[category])}")
        self.setModal(True)
        self.setMinimumWidth(560)
        self.setMinimumSize(760, 620)
        self.resize(900, 760)

        self._tabs = QTabWidget()
        self._button_box = None

        layout = QVBoxLayout()
        layout.addWidget(self._tabs)
        self._button_box = self._build_buttons()
        layout.addWidget(self._button_box)
        self.setLayout(layout)

        self._build_search_tab()
        self._build_manual_tab()
        from animevault.ui.liquid_dialog_styles import style_add_media_dialog
        style_add_media_dialog(self)

        if existing is not None:
            self._load_existing(existing)

    def _tr(self, text: str) -> str:
        return self._translations.get(text, text)

    # ── Tabs ───────────────────────────────────────────────────────

    def _build_search_tab(self) -> None:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setSpacing(10)

        hint = QLabel(
            self._tr("Search by title or describe the story you are looking for.")
        )
        hint.setObjectName("AddMediaHint")
        hint.setStyleSheet(f"color:{TEXT_SECONDARY};")
        layout.addWidget(hint)

        search_row = QHBoxLayout()
        self._search_edit = _SearchLineEdit()
        self._search_edit.setPlaceholderText(
            f"{self._tr('Search')} {self._tr(CATEGORY_LABELS[self._category])} by title or story..."
        )
        self._search_edit.searchRequested.connect(self._do_search)
        search_row.addWidget(self._search_edit, 1)

        self._search_button = QPushButton(self._tr("Search"))
        self._search_button.setObjectName("primaryButton")
        # Enter in the search field must only submit a search. Without this,
        # QDialog may activate its default OK button as well as returnPressed.
        self._search_button.setAutoDefault(False)
        self._search_button.setDefault(False)
        self._search_button.clicked.connect(self._do_search)
        search_row.addWidget(self._search_button)
        layout.addLayout(search_row)

        self._results = QListWidget()
        self._results.setSelectionMode(
            QListWidget.SelectionMode.ExtendedSelection
        )
        self._results.itemSelectionChanged.connect(
            self._update_add_selected_button
        )
        self._results.itemDoubleClicked.connect(lambda _: self._accept_candidate())
        self._results.setMinimumHeight(240)
        layout.addWidget(self._results)

        self._add_selected_button = QPushButton(f"{self._tr('Add Selected')} (0)")
        self._add_selected_button.setEnabled(False)
        self._add_selected_button.clicked.connect(
            self._add_selected_candidates
        )
        layout.addWidget(self._add_selected_button)

        self._status_label = QLabel("")
        self._status_label.setObjectName("AddMediaStatus")
        self._status_label.setStyleSheet(f"color:{TEXT_MUTED};")
        layout.addWidget(self._status_label)

        self._tabs.addTab(page, self._tr("Search"))

    def _build_manual_tab(self) -> None:
        page = QWidget()
        form = QFormLayout(page)
        form.setSpacing(9)
        form.setContentsMargins(14, 14, 14, 14)

        self._title_edit = QLineEdit()
        self._title_edit.setPlaceholderText(self._tr("Required"))
        form.addRow(self._tr("Title *:"), self._title_edit)

        if self._literature:
            self._category_combo = QComboBox()
            for value in ("manga", "manhwa", "manhua"):
                self._category_combo.addItem(self._tr(CATEGORY_LABELS[value]), value)
            self._category_combo.setCurrentIndex(self._category_combo.findData(self._category))
            form.addRow(self._tr("Category:"), self._category_combo)

            self._chapters_spin = QSpinBox()
            self._chapters_spin.setRange(0, 99999)
            form.addRow(self._tr("Chapters:"), self._chapters_spin)

            self._chapters_read_spin = QSpinBox()
            self._chapters_read_spin.setRange(0, 99999)
            form.addRow(self._tr("Chapters read:"), self._chapters_read_spin)

            self._volumes_spin = QSpinBox()
            self._volumes_spin.setRange(0, 9999)
            form.addRow(self._tr("Volumes:"), self._volumes_spin)
        else:
            self._episodes_spin = QSpinBox()
            self._episodes_spin.setRange(0, 99999)
            form.addRow(self._tr("Episodes:"), self._episodes_spin)

            self._episodes_watched_spin = QSpinBox()
            self._episodes_watched_spin.setRange(0, 99999)
            form.addRow(self._tr("Episodes watched:"), self._episodes_watched_spin)

        # Status uses literature wording when relevant.
        self._status_combo = QComboBox()
        labels = status_labels(self._category)
        for value in VALID_STATUSES:
            self._status_combo.addItem(self._tr(labels.get(value, value.title())), value)
        form.addRow(self._tr("Status:"), self._status_combo)

        self._tier_combo = _tier_combo()
        form.addRow(self._tr("Tier:"), self._tier_combo)

        self._favorite_check = QCheckBox(self._tr("Favorite"))
        form.addRow("", self._favorite_check)

        self._notes_edit = QTextEdit()
        self._notes_edit.setFixedHeight(72)
        self._notes_edit.setPlaceholderText(self._tr("Personal notes…"))
        form.addRow(self._tr("Notes:"), self._notes_edit)

        self._tabs.addTab(page, self._tr("Manual Entry"))

    def _build_buttons(self) -> QDialogButtonBox:
        buttons = QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        box = QDialogButtonBox(buttons)
        box.button(QDialogButtonBox.StandardButton.Ok).setText(self._tr("OK"))
        box.button(QDialogButtonBox.StandardButton.Cancel).setText(self._tr("Cancel"))
        for button in box.buttons():
            button.setAutoDefault(False)
            button.setDefault(False)
        box.accepted.connect(self._on_save)
        box.rejected.connect(self.reject)
        return box

    # ── Search ─────────────────────────────────────────────────────

    def _do_search(self) -> None:
        """Run a provider search in a background thread."""
        query = self._search_edit.text().strip()
        if not query:
            return

        self._results.clear()
        self._status_label.setText(self._tr("Searching…"))
        self._search_button.setEnabled(False)

        from animevault.ui.workers import LiteratureSearchWorker, SearchWorker

        if self._literature:
            worker = LiteratureSearchWorker(query, parent=self)
            worker.results_ready.connect(self._on_literature_results)
            worker.search_error.connect(self._on_search_error)
            worker.finished.connect(self._on_search_worker_finished)
        else:
            worker = SearchWorker(query, parent=self)
            worker.results_ready.connect(self._on_anime_results)
            worker.search_error.connect(self._on_search_error)
            worker.finished.connect(self._on_search_worker_finished)
        self._search_worker = worker
        worker.start()

    def _on_search_error(self, message: str) -> None:
        self._status_label.setText(f"{self._tr('Search failed')}: {message}")
        self._results.clear()

    def _on_search_worker_finished(self) -> None:
        """Join and release a completed search thread safely."""
        worker = self._search_worker

        if worker is not None:
            worker.wait()
            worker.deleteLater()
            self._search_worker = None

        self._search_button.setEnabled(True)

        pending = self._pending_done_code
        if pending is not None:
            self._pending_done_code = None
            super().done(pending)

    def _on_anime_results(self, results: list) -> None:
        self._results.clear()
        for meta in results:
            bits = " · ".join(
                x for x in (
                    meta.media_type,
                    f"{meta.episodes} ep" if meta.episodes else "",
                    meta.source_provider,
                ) if x
            )
            item = QListWidgetItem(f"{meta.best_title()}\n    {bits}")
            item.setData(Qt.ItemDataRole.UserRole, meta)
            self._results.addItem(item)
        if results:
            self._status_label.setText(f"{len(results)} {self._tr('result(s)')}")
        else:
            from animevault.services.search import is_descriptive_query

            if is_descriptive_query(self._search_edit.text()):
                self._status_label.setText(
                    self._tr("No matching local descriptions yet. Search a title first to build your private description cache.")
                )
            else:
                self._status_label.setText(self._tr("No results found."))

    def _on_literature_results(self, results: list) -> None:
        self._results.clear()
        for meta in results:
            bits = " · ".join(
                x for x in (
                    meta.category.capitalize(),
                    f"{meta.chapters} ch" if meta.chapters else "",
                    meta.source_provider,
                ) if x
            )
            item = QListWidgetItem(f"{meta.display_title()}\n    {bits}")
            item.setData(Qt.ItemDataRole.UserRole, meta)
            self._results.addItem(item)
        self._status_label.setText(
            f"{len(results)} {self._tr('result(s)')}" if results else self._tr("No results found.")
        )

    def _accept_candidate(self) -> None:
        """Save the highlighted provider result as a new entry."""
        row = self._results.currentRow()
        if row < 0:
            return
        meta = self._results.item(row).data(Qt.ItemDataRole.UserRole)
        if meta is None:
            return
        try:
            self._result_item = self._save_from_metadata(meta)
            self._result_items.append(self._result_item)
        except Exception as exc:
            QMessageBox.critical(self, self._tr("Could not save"), self._tr(str(exc)))
            return
        self.accept()

    def _update_add_selected_button(self) -> None:
        count = len(self._results.selectedItems())
        self._add_selected_button.setText(f"{self._tr('Add Selected')} ({count})")
        self._add_selected_button.setEnabled(count > 0)

    def _candidate_exists(self, meta) -> bool:
        """Check provider identity first, then an exact title match."""
        if self._literature:
            found = Literature.find_by_provider_id(
                anilist_id=getattr(meta, "anilist_id", None),
                kitsu_id=getattr(meta, "kitsu_id", None),
                mal_id=getattr(meta, "mal_id", None),
                category=self._category,
            )
            if found is not None:
                return True
            return Literature.find_by_title(
                meta.display_title(), category=self._category
            ) is not None

        from animevault.models.anime import Anime

        found = Anime.find_by_provider_id(
            anilist_id=getattr(meta, "anilist_id", None),
            mal_id=getattr(meta, "mal_id", None),
            kitsu_id=getattr(meta, "kitsu_id", None),
            tmdb_id=getattr(meta, "tmdb_id", None),
            anidb_id=getattr(meta, "anidb_id", None),
        )
        if found is not None:
            return True
        return Anime.find_by_title(meta.best_title()) is not None

    def _add_selected_candidates(self) -> None:
        """Add each selected search result independently, without closing."""
        succeeded = skipped = failed = 0
        for result in self._results.selectedItems():
            try:
                meta = result.data(Qt.ItemDataRole.UserRole)
                if meta is None:
                    raise ValueError("Selected result has no provider metadata.")
                if self._candidate_exists(meta):
                    skipped += 1
                    continue
                item = self._save_from_metadata(meta)
                self._result_item = item
                self._result_items.append(item)
                succeeded += 1
            except Exception:
                failed += 1
                logger.exception("Could not add selected search result")

        self._results.clearSelection()
        self._results.setCurrentRow(-1)
        self._update_add_selected_button()

        summary = (
            f"{self._tr('Successfully added')}: {succeeded}\n"
            f"{self._tr('Already existed / skipped')}: {skipped}\n"
            f"{self._tr('Failed')}: {failed}"
        )
        self._status_label.setText(summary.replace("\n", " · "))
        QMessageBox.information(self, self._tr("Batch addition complete"), summary)

    # ── Saving ─────────────────────────────────────────────────────

    def _save_from_metadata(self, meta):
        """Persist a provider result, then apply any manual personal fields."""
        from animevault.services.poster import download_poster

        if self._literature:
            item = Literature(
                id=None,
                title=meta.display_title(),
                category=self._category,
                title_en=getattr(meta, "title_en", "") or "",
                title_native=getattr(meta, "title_native", "") or "",
                synonyms=list(getattr(meta, "synonyms", []) or []),
                format=getattr(meta, "format", "") or "",
                synopsis=getattr(meta, "synopsis", "") or "",
                genres=list(getattr(meta, "genres", []) or []),
                authors=list(getattr(meta, "authors", []) or []),
                artists=list(getattr(meta, "artists", []) or []),
                chapters=int(getattr(meta, "chapters", 0) or 0),
                volumes=int(getattr(meta, "volumes", 0) or 0),
                started_at=getattr(meta, "started_at", "") or "",
                ended_at=getattr(meta, "ended_at", "") or "",
                origin_country=getattr(meta, "origin_country", "") or "",
                cover_url=getattr(meta, "cover_url", "") or "",
                anilist_id=getattr(meta, "anilist_id", None),
                mal_id=getattr(meta, "mal_id", None),
                source_provider=getattr(meta, "source_provider", "anilist"),
                status=self._status_combo.currentData()
                or "watching",
                tier=self._tier_combo.currentData() or None,
            )
            if item.cover_url:
                local = download_poster(item.cover_url)
                if local:
                    item.cover_path = local
            item.save()
            return item

        from animevault.services.enrichment import anime_from_metadata

        item = anime_from_metadata(meta)
        item.status = self._status_combo.currentData() or "plan_to_watch"
        item.tier = self._tier_combo.currentData() or None
        if meta.poster_url:
            local = download_poster(meta.poster_url)
            if local:
                item.poster_path = local
        item.save()
        return item

    def _auto_complete_when_finished(self, item) -> None:
        """Honor the Library preference when saving a fully-progressed item."""
        enabled = QSettings("AnimeVault", "AnimeVault").value(
            "library/auto_complete", False, type=bool
        )
        progress = getattr(item, "episodes_watched", None)
        total = getattr(item, "episodes", None)
        if progress is None:
            progress = getattr(item, "chapters_read", 0)
            total = getattr(item, "chapters", None)
        if should_auto_complete(progress or 0, total, enabled):
            item.status = "completed"

    def _on_save(self) -> None:
        """Save from the manual tab (or the selected search result)."""
        if self._results.currentRow() >= 0 and self._tabs.currentIndex() == 0:
            self._accept_candidate()
            return
        if self._tabs.currentIndex() == 0 and self._result_items:
            self.accept()
            return

        title = self._title_edit.text().strip()
        if not title:
            QMessageBox.warning(self, self._tr("Missing title"), self._tr("Please enter a title."))
            self._tabs.setCurrentIndex(1)
            self._title_edit.setFocus()
            return

        status = self._status_combo.currentData() or "plan_to_watch"
        tier = self._tier_combo.currentData() or None
        notes = self._notes_edit.toPlainText().strip()
        favorite = self._favorite_check.isChecked()

        if self._literature:
            category = self._category_combo.currentData()
            if self._existing is not None and isinstance(self._existing, Literature):
                item = self._existing
                item.category = category
                item.chapters = self._chapters_spin.value()
                item.chapters_read = self._chapters_read_spin.value()
                item.volumes = self._volumes_spin.value()
            else:
                item = Literature(
                    id=None, title=title, category=category,
                    chapters=self._chapters_spin.value(),
                    chapters_read=self._chapters_read_spin.value(),
                    volumes=self._volumes_spin.value(),
                )
            item.status = status
            self._auto_complete_when_finished(item)
            item.tier = tier
            item.notes = notes
            item.favorite = favorite
            item.save()
        else:
            from animevault.models.anime import Anime

            if self._existing is not None and isinstance(self._existing, Anime):
                item = self._existing
            else:
                item = Anime(id=None, title=title)
            item.episodes = self._episodes_spin.value()
            item.episodes_watched = self._episodes_watched_spin.value()
            item.status = status
            self._auto_complete_when_finished(item)
            item.tier = tier
            item.notes = notes
            item.favorite = favorite
            item.save()

        self._result_item = item
        self._result_items.append(item)
        self.accept()

    # ── Existing item ──────────────────────────────────────────────

    def _load_existing(self, item) -> None:
        """Pre-fill the manual tab from *item* and open it directly."""
        self._tabs.setCurrentIndex(1)
        self._title_edit.setText(item.title)
        self._search_edit.setText(item.title)

        index = self._status_combo.findData(item.status)
        if index >= 0:
            self._status_combo.setCurrentIndex(index)
        _set_tier(self._tier_combo, getattr(item, "tier", None))
        self._favorite_check.setChecked(bool(getattr(item, "favorite", False)))
        self._notes_edit.setPlainText(getattr(item, "notes", "") or "")

        if self._literature and isinstance(item, Literature):
            cat_index = self._category_combo.findData(item.category)
            if cat_index >= 0:
                self._category_combo.setCurrentIndex(cat_index)
            self._chapters_spin.setValue(item.chapters or 0)
            self._chapters_read_spin.setValue(item.chapters_read or 0)
            self._volumes_spin.setValue(item.volumes or 0)
        elif not self._literature and hasattr(item, "episodes"):
            self._episodes_spin.setValue(item.episodes or 0)
            self._episodes_watched_spin.setValue(item.episodes_watched or 0)

    def accept(self) -> None:
        self.done(QDialog.DialogCode.Accepted)

    def reject(self) -> None:
        result = (
            QDialog.DialogCode.Accepted
            if self._result_items
            else QDialog.DialogCode.Rejected
        )
        self.done(result)

    def done(self, result: int) -> None:
        """Defer dialog completion until its search thread has stopped."""
        if result == QDialog.DialogCode.Rejected and self._result_items:
            result = QDialog.DialogCode.Accepted

        worker = self._search_worker

        if worker is not None and worker.isRunning():
            self._pending_done_code = int(result)
            self._search_button.setEnabled(False)
            self._status_label.setText(
                self._tr("Waiting for the active search to finish safely...")
            )
            return

        self._pending_done_code = None

        if worker is not None:
            worker.wait()
            worker.deleteLater()
            self._search_worker = None

        super().done(result)

    def closeEvent(self, event) -> None:
        """Ignore window close while a search thread is active."""
        worker = self._search_worker

        if worker is not None and worker.isRunning():
            self._pending_done_code = int(
                QDialog.DialogCode.Accepted
                if self._result_items
                else QDialog.DialogCode.Rejected
            )
            self._search_button.setEnabled(False)
            self._status_label.setText(
                self._tr("Finishing the active search safely...")
            )
            event.ignore()
            return

        super().closeEvent(event)

    @property
    def result_item(self):
        return self._result_item

    @property
    def result_items(self):
        return list(self._result_items)
