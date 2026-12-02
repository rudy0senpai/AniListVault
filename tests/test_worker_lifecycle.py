"""Regression tests for safe dialog and worker shutdown."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtWidgets import QApplication, QDialog

from animevault.ui.add_media_dialog import AddMediaDialog
from animevault.ui.workers import SearchWorker, LiteratureSearchWorker
from animevault.ui.main_window import MainWindow
import animevault.services.workers as enrichment_workers
from animevault.services.import_tree import NodeState
from animevault.services.workers import BulkEnrichmentWorker


@pytest.fixture(scope="module")
def qt_app():
    return QApplication.instance() or QApplication([])


class FakeWorker:
    def __init__(self):
        self.running = True
        self.cancelled = False
        self.waited = False
        self.deleted = False

    def isRunning(self):
        return self.running

    def cancel(self):
        self.cancelled = True

    def wait(self):
        self.waited = True
        return True

    def deleteLater(self):
        self.deleted = True


def test_add_dialog_defers_close_until_search_finishes(qt_app):
    dialog = AddMediaDialog()
    dialog.show()
    qt_app.processEvents()

    worker = FakeWorker()
    dialog._search_worker = worker

    dialog.close()
    qt_app.processEvents()

    assert dialog.isVisible()
    assert dialog._pending_done_code == int(QDialog.DialogCode.Rejected)

    worker.running = False
    dialog._on_search_worker_finished()
    qt_app.processEvents()

    assert worker.waited
    assert worker.deleted
    assert dialog.isHidden()
    assert dialog.result() == int(QDialog.DialogCode.Rejected)

    dialog.deleteLater()
    qt_app.processEvents()


def test_add_dialog_defers_accept_until_search_finishes(qt_app):
    dialog = AddMediaDialog()
    dialog.show()
    qt_app.processEvents()

    worker = FakeWorker()
    dialog._search_worker = worker

    dialog.accept()
    qt_app.processEvents()

    assert dialog.isVisible()
    assert dialog._pending_done_code == int(QDialog.DialogCode.Accepted)

    worker.running = False
    dialog._on_search_worker_finished()
    qt_app.processEvents()

    assert dialog.isHidden()
    assert dialog.result() == int(QDialog.DialogCode.Accepted)

    dialog.deleteLater()
    qt_app.processEvents()


def test_main_window_defers_close_until_enrichment_stops(
    qt_app, migrated_database
):
    window = MainWindow()
    window.show()
    qt_app.processEvents()

    worker = FakeWorker()
    window._bulk_worker = worker

    window.close()
    qt_app.processEvents()

    assert window.isVisible()
    assert worker.cancelled
    assert window._shutdown_requested

    worker.running = False
    window._on_bulk_worker_stopped()
    qt_app.processEvents()

    assert worker.waited
    assert worker.deleted
    assert window._bulk_worker is None
    assert window.isHidden()

    window.deleteLater()
    QCoreApplication.sendPostedEvents(
        None, QEvent.Type.DeferredDelete
    )
    qt_app.processEvents()
    QCoreApplication.sendPostedEvents(
        None, QEvent.Type.DeferredDelete
    )
    qt_app.processEvents()

def test_bulk_worker_cancels_queued_poster_downloads(
    qt_app, migrated_database, tmp_path, monkeypatch
):
    """A cancellation must prevent queued poster jobs from starting."""
    from threading import Event

    first_started = Event()
    second_started = Event()
    release_first = Event()

    def controlled_download(url):
        if url.endswith("first"):
            first_started.set()
            release_first.wait(5)
            return str(tmp_path / "first-poster.jpg")

        second_started.set()
        return str(tmp_path / "second-poster.jpg")

    monkeypatch.setattr(
        enrichment_workers, "download_poster", controlled_download
    )

    class PosterOnlyItem:
        def __init__(self, identifier, title, poster_url):
            self.id = identifier
            self.title = title
            self.category = "anime"
            self.synopsis = "Metadata already available"
            self.anilist_id = identifier
            self.mal_id = None
            self.kitsu_id = None
            self.tmdb_id = None
            self.poster_url = poster_url
            self.poster_path = ""
            self.cover_url = ""
            self.cover_path = ""
            self.source_provider = ""

        def save(self, commit=True):
            return None

    items = [
        PosterOnlyItem(900001, "Cancellation First", "https://example.invalid/first"),
        PosterOnlyItem(900002, "Cancellation Second", "https://example.invalid/second"),
    ]

    worker = BulkEnrichmentWorker(
        items,
        metadata_workers=1,
        poster_workers=1,
        checkpoint_path=tmp_path / "poster-cancellation-checkpoint.json",
    )

    worker.start()

    try:
        assert first_started.wait(3), "First poster task did not start."

        # The first task occupies the only poster thread. The second is queued.
        assert worker.isRunning()
        assert not second_started.is_set()

        worker.cancel()
        release_first.set()

        assert worker.wait(7000), "Bulk worker did not stop within 7 seconds."
        assert worker.isFinished()
        assert not second_started.is_set(), (
            "A queued poster task started after cancellation was requested."
        )

        states = {
            entry.title: entry.state
            for entry in worker._tree.iter_entries()
        }

        assert states["Cancellation First"] == NodeState.COMPLETED
        assert states["Cancellation Second"] == NodeState.CANCELLED

    finally:
        release_first.set()
        if worker.isRunning():
            worker.wait(7000)
        worker.deleteLater()
        qt_app.processEvents()

@pytest.mark.parametrize(
    "worker_type",
    [SearchWorker, LiteratureSearchWorker],
    ids=["anime-search", "literature-search"],
)
def test_real_search_worker_defers_dialog_close(qt_app, worker_type):
    """A real search QThread must finish before its dialog is destroyed."""
    from threading import Event

    search_started = Event()
    allow_search_to_finish = Event()

    class ControlledSearchService:
        def search(self, query):
            assert query == "Controlled lifecycle query"
            search_started.set()

            if not allow_search_to_finish.wait(5):
                raise TimeoutError("Test did not release the controlled search.")

            return []

    dialog = AddMediaDialog()
    dialog.show()
    qt_app.processEvents()

    worker = worker_type(
        "Controlled lifecycle query",
        parent=dialog,
        search_service=ControlledSearchService(),
    )

    dialog._search_worker = worker
    worker.finished.connect(dialog._on_search_worker_finished)

    worker.start()

    try:
        assert search_started.wait(3), "Search thread did not enter its service."

        # Request closure while the actual QThread is still executing.
        dialog.close()
        qt_app.processEvents()

        assert dialog.isVisible()
        assert dialog._pending_done_code == int(QDialog.DialogCode.Rejected)
        assert worker.isRunning()

        allow_search_to_finish.set()

        assert worker.wait(3000), "Search worker did not terminate."

        # Deliver the queued QThread.finished callback to the dialog.
        qt_app.processEvents()

        assert dialog._search_worker is None
        assert dialog.isHidden()
        assert dialog.result() == int(QDialog.DialogCode.Rejected)

    finally:
        allow_search_to_finish.set()

        if worker.isRunning():
            worker.wait(3000)

        dialog.deleteLater()
        QCoreApplication.sendPostedEvents(
            None, QEvent.Type.DeferredDelete
        )
        qt_app.processEvents()
        QCoreApplication.sendPostedEvents(
            None, QEvent.Type.DeferredDelete
        )
        qt_app.processEvents()

def test_bulk_worker_cancels_queued_metadata_lookup(
    qt_app, migrated_database, tmp_path, monkeypatch
):
    """A queued provider lookup must not start after cancellation."""
    from threading import Event

    from animevault.models.anime import Anime
    from animevault.services.providers.base import AnimeMetadata

    first_started = Event()
    second_started = Event()
    release_first = Event()

    first = Anime.create(title="Metadata Cancellation First")
    second = Anime.create(title="Metadata Cancellation Second")

    def controlled_lookup(_node, item, _force_refresh=False):
        if item.title == "Metadata Cancellation First":
            first_started.set()
            if not release_first.wait(5):
                raise TimeoutError("Test did not release the first lookup.")

            return AnimeMetadata(
                title=item.title,
                synopsis="Controlled test metadata",
                anilist_id=990001,
                source_provider="controlled-test",
            )

        if item.title == "Metadata Cancellation Second":
            second_started.set()
            return AnimeMetadata(
                title=item.title,
                synopsis="Should never be fetched",
                anilist_id=990002,
                source_provider="controlled-test",
            )

        raise AssertionError(f"Unexpected lookup for {item.title!r}")

    monkeypatch.setattr(
        BulkEnrichmentWorker,
        "_fetch_metadata",
        staticmethod(controlled_lookup),
    )

    worker = BulkEnrichmentWorker(
        [first, second],
        metadata_workers=1,
        poster_workers=1,
        checkpoint_path=tmp_path / "metadata-cancellation-checkpoint.json",
    )

    worker.start()

    try:
        assert first_started.wait(3), "First metadata lookup did not start."
        assert worker.isRunning()
        assert not second_started.is_set()

        # Cancel while the first provider lookup is blocked and the second
        # lookup is still queued in the executor.
        worker.cancel()
        release_first.set()

        assert worker.wait(7000), "Bulk worker did not stop within 7 seconds."
        assert worker.isFinished()

        assert not second_started.is_set(), (
            "Queued metadata lookup started after cancellation."
        )

        states = {
            entry.title: entry.state
            for entry in worker._tree.iter_entries()
        }

        assert states["Metadata Cancellation First"] == NodeState.CANCELLED
        assert states["Metadata Cancellation Second"] == NodeState.CANCELLED

    finally:
        release_first.set()

        if worker.isRunning():
            worker.wait(7000)

        worker.deleteLater()
        qt_app.processEvents()

