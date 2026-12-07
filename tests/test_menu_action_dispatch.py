"""Regression tests for LibraryBridge.menuAction dispatch.

The bridge must not eagerly resolve owner handlers. A missing optional owner
method (notably ``_show_about``) must not break construction or unrelated
actions, and invalid action arguments must be logged rather than raise.
"""

from __future__ import annotations

import logging

import pytest
from PySide6.QtCore import QObject

from animevault.ui import web_view
from animevault.ui.web_view import LibraryBridge


class RecordingOwner(QObject):
    """Owner stand-in with every handler used by the menu-action registry."""

    def __init__(self) -> None:
        super().__init__()
        self.calls: list[str | tuple[str, bool]] = []
        self.exports: list[str] = []

        self._on_add = lambda: self.calls.append("add_media")
        self._show_dashboard = lambda: self.calls.append("dashboard")
        self._show_recommendations = lambda: self.calls.append("recommendations")
        self._show_settings_panel = lambda: self.calls.append("settings")
        self._on_import_xlsx = lambda: self.calls.append("import_xlsx")
        self._on_import_csv = lambda: self.calls.append("import_csv")
        self._on_import_sql = lambda: self.calls.append("import_sql")
        self._on_export = self._record_export
        self._on_backup = lambda: self.calls.append("backup")
        self._on_bulk_enrich = lambda refresh_all, items=None: self.calls.append(
            ("bulk_enrich", refresh_all)
        )
        self._on_cloud_sync = lambda: self.calls.append("cloud_sync")
        self._show_about = lambda: self.calls.append("about")
        self._show_readme = lambda: self.calls.append("readme")
        self._on_delete_selected = lambda: self.calls.append("delete_selected")
        self._on_bulk_edit_selected = lambda: self.calls.append("bulk_edit")
        self._retry_failed_enrichment = lambda: self.calls.append("retry_failed")
        self._toggle_selection_mode = lambda: self.calls.append("toggle_selection_mode")

    def _record_export(self, fmt: str) -> None:
        self.exports.append(fmt)


def _immediate_timer(monkeypatch) -> None:
    """Execute deferred Qt callbacks synchronously for the test."""
    monkeypatch.setattr(web_view.QTimer, "singleShot", lambda delay, callback: callback())


def test_missing_about_does_not_break_unrelated_action(monkeypatch, caplog):
    owner = RecordingOwner()
    del owner._show_about
    _immediate_timer(monkeypatch)

    bridge = LibraryBridge(owner)
    bridge.menuAction("settings")

    assert owner.calls == ["settings"]


def test_missing_about_is_logged_and_about_returns(caplog):
    caplog.set_level(logging.ERROR)
    owner = RecordingOwner()
    del owner._show_about

    bridge = LibraryBridge(owner)
    bridge.menuAction("about")

    assert owner.calls == []
    assert "Action handler unavailable" in caplog.text
    assert "_show_about" in caplog.text


def test_about_action_calls_show_about():
    owner = RecordingOwner()
    bridge = LibraryBridge(owner)

    bridge.menuAction("about")

    assert owner.calls == ["about"]


def test_add_media_action_calls_owner(monkeypatch):
    owner = RecordingOwner()
    _immediate_timer(monkeypatch)
    bridge = LibraryBridge(owner)

    bridge.menuAction("add_media")

    assert owner.calls == ["add_media"]


@pytest.mark.parametrize(
    "action,expected",
    [
        ("import_xlsx", "import_xlsx"),
        ("import_csv", "import_csv"),
        ("import_sql", "import_sql"),
    ],
)
def test_import_actions_call_owner(action, expected):
    owner = RecordingOwner()
    bridge = LibraryBridge(owner)

    bridge.menuAction(action)

    assert owner.calls == [expected]


@pytest.mark.parametrize(
    "action,expected",
    [
        ("export_csv", "csv"),
        ("export_xlsx", "xlsx"),
        ("export_ods", "ods"),
        ("export_sql", "sql"),
    ],
)
def test_export_actions_preserve_format(action, expected):
    owner = RecordingOwner()
    bridge = LibraryBridge(owner)

    bridge.menuAction(action)

    assert owner.exports == [expected]


@pytest.mark.parametrize(
    "action,expected",
    [
        ("fetch_missing", ("bulk_enrich", False)),
        ("refresh_all", ("bulk_enrich", True)),
    ],
)
def test_bulk_actions_preserve_refresh_flag(action, expected):
    owner = RecordingOwner()
    bridge = LibraryBridge(owner)

    bridge.menuAction(action)

    assert owner.calls == [expected]


def test_settings_panel_alias_calls_same_handler(monkeypatch):
    owner = RecordingOwner()
    _immediate_timer(monkeypatch)
    bridge = LibraryBridge(owner)

    bridge.menuAction("settings_panel")

    assert owner.calls == ["settings"]


def test_real_main_window_about_bridge(monkeypatch, migrated_database, tmp_path):
    """The real bridge -> MainWindow -> About handler path, with the dialog no-op."""
    from PySide6.QtCore import QSettings
    from PySide6.QtWidgets import QApplication, QMessageBox

    from animevault import __version__
    from animevault.ui.main_window import MainWindow
    from animevault.ui.web_view import LibraryBridge

    app = QApplication.instance() or QApplication([])
    QSettings.setDefaultFormat(QSettings.Format.IniFormat)
    QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, str(tmp_path))
    QSettings("AnimeVault", "AnimeVault").clear()

    shown = {}

    def fake_about(parent, title, text, *args, **kwargs):
        shown["title"] = title
        shown["text"] = text
        return None

    monkeypatch.setattr(QMessageBox, "about", staticmethod(fake_about))
    window = MainWindow()
    try:
        bridge = LibraryBridge(window)
        bridge.menuAction("about")
    finally:
        window.close()

    assert shown["title"] == "About AnimeVault"
    assert "AnimeVault" in shown["text"]
    assert __version__ in shown["text"]


def test_unknown_action_is_explicit(caplog):
    caplog.set_level(logging.ERROR)
    owner = RecordingOwner()
    bridge = LibraryBridge(owner)

    bridge.menuAction("not_a_real_action")

    assert owner.calls == []
    assert "Unknown menu action" in caplog.text


@pytest.mark.parametrize("bad_action", [None, 123, ["settings"]])
def test_invalid_action_argument_is_handled(caplog, bad_action):
    caplog.set_level(logging.ERROR)
    owner = RecordingOwner()
    bridge = LibraryBridge(owner)

    bridge.menuAction(bad_action)

    assert owner.calls == []
    assert "Invalid menu action argument" in caplog.text


def test_every_canonical_action_has_a_main_window_handler():
    from animevault.ui.main_window import MainWindow

    assert set(LibraryBridge.MENU_ACTION_SPECS) == set(LibraryBridge.CANONICAL_ACTIONS)
    missing = [
        action
        for action, (method_name, _args) in LibraryBridge.MENU_ACTION_SPECS.items()
        if not callable(getattr(MainWindow, method_name, None))
    ]
    assert missing == []


def test_show_about_uses_established_dialog(monkeypatch):
    from animevault import __version__
    from animevault.ui import main_window

    calls: list[tuple[str, str]] = []

    class FakeMessageBox:
        @staticmethod
        def about(parent, title, text):
            calls.append((title, text))

    monkeypatch.setattr(main_window, "QMessageBox", FakeMessageBox)

    main_window.MainWindow._show_about(object())

    assert len(calls) == 1
    title, text = calls[0]
    assert title == "About AnimeVault"
    assert __version__ in text
    assert "PySide6" in text