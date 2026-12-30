"""Tests for UI dialog and card interaction flows in offscreen mode."""

from __future__ import annotations

import os

from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from animevault.models.anime import Anime
from animevault.services.providers.base import AnimeMetadata
from animevault.ui.add_anime_dialog import AddAnimeDialog
from animevault.ui.anime_card import AnimeCard

# Ensure Qt can run in headless CI/test environments
os.environ["QT_QPA_PLATFORM"] = "offscreen"


class TestUIFlow:
    @classmethod
    def setup_class(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_overview_removal_moves_summary_metrics_into_header(self, migrated_database, tmp_path):
        from PySide6.QtCore import QSettings, Qt
        from PySide6.QtWidgets import QPushButton, QScrollArea
        from animevault.ui.main_window import MainWindow

        QSettings.setDefaultFormat(QSettings.Format.IniFormat)
        QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, str(tmp_path))
        settings = QSettings("AnimeVault", "AnimeVault")
        settings.clear()
        window = MainWindow()
        window.resize(900, 650)
        window.show()
        # The native header is hidden in the React/web view mode; show it for
        # this layout regression test so its nav widgets are actually laid out.
        window._header.show()
        for _ in range(5):
            self.app.processEvents()
            QTest.qWait(20)

        assert not hasattr(window, "_overview")
        assert not hasattr(window, "_overview_toggle")
        assert set(window._nav_buttons) == {"anime", "manga", "manhwa", "manhua"}
        assert len(window._summary_kpis) == 4
        assert [pill.caption_label.text() for pill in window._summary_kpis.values()] == [
            "Anime",
            "Watching",
            "Complete",
            "Plan to watch",
        ]
        expected = {
            "manga": ["Manga", "Reading", "Complete", "Plan to read"],
            "manhwa": ["Manhwa", "Reading", "Complete", "Plan to read"],
            "manhua": ["Manhua", "Reading", "Complete", "Plan to read"],
        }
        for category, labels in expected.items():
            window._topbar.set_category(category)
            assert len(window._summary_kpis) == 4
            assert [pill.caption_label.text() for pill in window._summary_kpis.values()] == labels

        from types import SimpleNamespace

        window._topbar.set_category("manga")
        window._update_header_summary(
            [SimpleNamespace(status="watching"), SimpleNamespace(status="completed")],
            [
                SimpleNamespace(category="manga", status="watching"),
                SimpleNamespace(category="manga", status="completed"),
                SimpleNamespace(category="manga", status="plan_to_watch"),
            ],
        )
        assert window._summary_kpis["manga_total"].value_label.text() == "3"
        assert window._summary_kpis["manga_reading"].value_label.text() == "1"
        assert window._summary_kpis["manga_completed"].value_label.text() == "1"
        assert window._summary_kpis["manga_planned"].value_label.text() == "1"
        summary = window.findChild(QScrollArea, "headerSummaryScroll")
        assert summary is not None
        assert summary.widget() is not None
        assert summary.horizontalScrollBarPolicy() == Qt.ScrollBarPolicy.ScrollBarAsNeeded
        nav_widgets = [*window._nav_buttons.values(), window.findChild(QPushButton, "settingsButton")]
        assert all(button is not None for button in nav_widgets)
        assert all(nav_widgets[i].geometry().right() < nav_widgets[i + 1].geometry().left() or nav_widgets[i].geometry().intersects(nav_widgets[i + 1].geometry()) is False for i in range(len(nav_widgets) - 1))
        window.close()
        settings.clear()

    def test_header_summary_is_not_a_separate_overview_sidebar(self, migrated_database, tmp_path):
        from PySide6.QtCore import QSettings, Qt
        from PySide6.QtWidgets import QScrollArea
        from animevault.ui.main_window import MainWindow

        QSettings.setDefaultFormat(QSettings.Format.IniFormat)
        QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, str(tmp_path))
        window = MainWindow()
        assert not hasattr(window, "_overview_scroll")
        assert window._body.count() == 1
        assert window._body.itemAt(0).widget() is window._library_surface
        assert window._library_surface.indexOf(window._grid) >= 0
        assert window._library_surface.currentWidget() in (
            window._grid, window._web_view
        )
        summary = window.findChild(QScrollArea, "headerSummaryScroll")
        assert summary is not None
        assert summary.verticalScrollBarPolicy() == Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        window.close()


    def test_main_window_glass_surfaces_use_primary_bubble_button(self, migrated_database, tmp_path):
        from PySide6.QtCore import QSettings
        from PySide6.QtWidgets import QToolButton, QScrollArea
        from animevault.ui.main_window import MainWindow
        from animevault.ui.visual_effects import RadialGradientLabel

        QSettings.setDefaultFormat(QSettings.Format.IniFormat)
        QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, str(tmp_path))
        QSettings("AnimeVault", "AnimeVault").clear()
        window = MainWindow()
        window.show()
        self.app.processEvents()

        assert window.findChild(RadialGradientLabel, "appTitle") is not None
        assert window._grid.objectName() == "cardGrid"
        assert "QWidget#centralWidget" in window.styleSheet()
        summary = window.findChild(QScrollArea, "headerSummaryScroll")
        assert summary is not None
        assert "transparent" in summary.viewport().styleSheet()
        primary = window.findChild(QToolButton, "primaryButton")
        assert primary is not None and primary.isEnabled()
        assert primary.property("bubbleVariant") == "primary"
        assert "Recommendations" in primary.text()
        window.close()

    def test_classic_topbar_type_options_follow_category_and_survive_refresh(
        self, migrated_database, tmp_path
    ):
        from PySide6.QtCore import QSettings
        from PySide6.QtWidgets import QToolButton
        from animevault.ui.main_window import MainWindow

        QSettings.setDefaultFormat(QSettings.Format.IniFormat)
        QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, str(tmp_path))
        QSettings("AnimeVault", "AnimeVault").clear()
        window = MainWindow()
        window.resize(1600, 900)
        window._experience_id = "classic"
        window._apply_experience_visibility()
        window.show()
        self.app.processEvents()

        topbar = window._topbar
        assert [topbar.format_combo.itemText(i) for i in range(topbar.format_combo.count())] == [
            "All",
            "TV",
            "OVA",
            "ONA",
            "Movie",
            "Special",
            "Music",
        ]
        tools = next(
            button
            for button in topbar.findChildren(QToolButton)
            if button.text().startswith("Tools")
        )
        assert [action.text() for action in tools.menu().actions() if action.text()] == [
            "Import library from csv",
            "Import library from sql",
            "Import library from xlsx",
            "Export Library to csv",
            "Export Library to sql",
            "Export Library to xlsx",
            "Fetch missing data",
            "Dashboard",
        ]

        window._on_category_changed("manga")
        for _ in range(3):
            self.app.processEvents()
        assert [topbar.format_combo.itemText(i) for i in range(topbar.format_combo.count())] == [
            "All",
            "Manga",
            "Novel",
            "One Shot",
        ]
        assert topbar.format_combo.itemData(1) == "MANGA"

        window.refresh()
        self.app.processEvents()
        assert [topbar.format_combo.itemText(i) for i in range(topbar.format_combo.count())] == [
            "All",
            "Manga",
            "Novel",
            "One Shot",
        ]

        window._on_category_changed("anime")
        for _ in range(3):
            self.app.processEvents()
        anime_labels = [topbar.format_combo.itemText(i) for i in range(topbar.format_combo.count())]
        assert "Movie" in anime_labels
        assert "Music" in anime_labels
        assert topbar.format_combo.itemData(4) == "MOVIE"

        window.close()
        QSettings("AnimeVault", "AnimeVault").clear()

    def test_classic_topbar_has_no_hide_toggle_and_view_setting_syncs(
        self, migrated_database, tmp_path
    ):
        from PySide6.QtCore import QSettings
        from animevault.ui.main_window import MainWindow

        QSettings.setDefaultFormat(QSettings.Format.IniFormat)
        QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, str(tmp_path))
        QSettings("AnimeVault", "AnimeVault").clear()
        window = MainWindow()
        window.resize(1600, 900)
        window._experience_id = "classic"
        window._apply_experience_visibility()
        window.show()
        self.app.processEvents()

        assert not hasattr(window, "_classic_topbar_toggle_bar")
        assert not hasattr(window, "_classic_topbar_hidden")
        assert window._topbar.height() < 260

        window._topbar.set_view_mode("List")
        self.app.processEvents()
        assert window._settings.value("library/view") == "List"
        assert window._grid._view_mode == "List"
        assert window._topbar._current_view == "List"

        window.set_library_defaults(
            view="Compact",
            show_progress=True,
            confirm_delete=True,
            auto_complete=False,
        )
        self.app.processEvents()
        assert window._settings.value("library/view") == "Compact"
        assert window._grid._view_mode == "Compact"
        assert window._topbar._current_view == "Compact"

        window.resize(2385, 900)
        for _ in range(5):
            self.app.processEvents()
        assert window._topbar._primary_wide is True
        assert window._topbar.height() < 220
        actions = window._topbar._actions_row.geometry()
        summary = window._topbar._summary_group.geometry()
        assert actions.right() < summary.left()
        assert summary.left() - actions.right() >= 16
        assert summary.right() <= window._topbar.width()

        window.close()
        QSettings("AnimeVault", "AnimeVault").clear()

    def test_recommendations_open_in_one_independent_reusable_window(self, migrated_database, tmp_path, monkeypatch):
        from PySide6.QtCore import QSettings, Qt, Signal
        from PySide6.QtWidgets import QDialog
        from animevault.ui.main_window import MainWindow
        import animevault.ui.recommendations_window as rec_module

        class StubWindow(QDialog):
            addRequested = Signal(str)

            def __init__(self, library_provider, state_dir, parent=None):
                super().__init__(parent, Qt.WindowType.Window)
                self.library_provider = library_provider
                self.state_dir = state_dir
                self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)

        # Patch the class used by the real open_recommendations() helper.
        monkeypatch.setattr(rec_module, 'RecommendationsWindow', StubWindow)
        monkeypatch.setattr(rec_module, '_WIN', None)

        QSettings.setDefaultFormat(QSettings.Format.IniFormat)
        QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, str(tmp_path))
        window = MainWindow()
        window.show()

        window._show_recommendations()
        first = window._recommendation_window
        assert first is not None and first.isVisible() and first.isWindow()
        assert callable(first.library_provider)
        assert first.state_dir is not None

        # Repeated requests must raise the same live window.
        window._show_recommendations()
        assert window._recommendation_window is first

        # Closing must destroy the old window and clear both references.
        first.close()
        self.app.processEvents()
        assert not window.isHidden()
        assert window._recommendation_window is None
        assert rec_module._WIN is None

        # A subsequent request must create a fresh window.
        window._show_recommendations()
        second = window._recommendation_window
        assert second is not None and second is not first
        assert second.isVisible() and second.isWindow()

        second.close()
        self.app.processEvents()
        window.close()
    def test_add_anime_dialog_manual_entry(self, isolated_database):
        dlg = AddAnimeDialog()
        dlg._title_edit.setText("Cowboy Bebop")
        dlg._episodes_spin.setValue(26)
        dlg._status_combo.setCurrentText("completed")
        dlg._score_edit.setText("9.5")
        dlg._on_accept()

        saved = dlg.anime
        assert saved is not None
        assert saved.title == "Cowboy Bebop"
        assert saved.episodes == 26
        assert saved.status == "completed"
        assert saved.score == 9.5

    def test_dashboard_query_matches_the_library_filter_and_ranking(self, migrated_database, tmp_path, monkeypatch):
        from PySide6.QtCore import QSettings
        from animevault.models.literature import Literature
        from animevault.ui.main_window import MainWindow

        QSettings.setDefaultFormat(QSettings.Format.IniFormat)
        QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, str(tmp_path))
        window = MainWindow()
        window._media_cache = (
            [
                Anime(id=201, title="Action high", score=9, genres=["Action"]),
                Anime(id=202, title="Drama low", score=6, genres=["Drama"]),
            ],
            [
                Literature(id=203, title="Action manga", category="manga", genres=["Action"]),
            ],
        )
        monkeypatch.setattr(window, "_show_library", lambda: None)

        window._apply_dashboard_filters(
            {"genre": ["Action", "Drama"]},
            "highest_score",
        )
        items, _, _ = window._load_items()

        assert [item.id for item in items] == [201, 202, 203]
        assert window._sort_mode == "score_desc"
        window.close()

    def test_add_anime_dialog_candidate_selection_and_duplicate(self, isolated_database):
        dlg = AddAnimeDialog()
        meta = AnimeMetadata(
            title="Naruto",
            title_ja="NARUTO -ナルト-",
            title_en="Naruto",
            episodes=220,
            media_type="TV",
            airing_status="FINISHED",
            genres=["Action", "Adventure"],
            synopsis="Ninja story",
            anilist_id=20,
            source_provider="anilist",
        )
        # Simulate provider search result
        dlg._on_search_results([meta])
        assert dlg._results_table.rowCount() == 1
        assert dlg._title_edit.text() == "Naruto"
        assert dlg._title_ja_edit.text() == "NARUTO -ナルト-"
        assert dlg._episodes_spin.value() == 220
        assert dlg._genres_edit.text() == "Action, Adventure"

        dlg._status_combo.setCurrentText("watching")
        dlg._on_accept()
        saved = dlg.anime
        assert saved is not None
        assert saved.anilist_id == 20

        # Now open dialog again and simulate selecting the same anime
        dlg2 = AddAnimeDialog()
        dlg2._on_search_results([meta])
        # Duplicate banner should be visible
        assert dlg2._existing_anime is not None
        assert dlg2._existing_anime.id == saved.id
        assert not dlg2._dup_banner.isHidden()

    def test_anime_card_delete_signal(self, isolated_database):
        anime = Anime.create(title="Trigun", episodes=26)
        card = AnimeCard(anime)

        deleted_tracker = []
        card.deleted.connect(lambda a: deleted_tracker.append(a.id))

        # Directly invoke delete logic
        anime_id = anime.id
        anime.delete()
        card.deleted.emit(anime)

        assert deleted_tracker == [anime_id]
        assert Anime.find_by_id(anime_id) is None


def test_settings_button_opens_visible_dialog(migrated_database, tmp_path):
    """The header settings button opens a visible settings dialog."""
    from PySide6.QtCore import QEventLoop, QSettings, QTimer
    from PySide6.QtWidgets import QApplication, QDialog, QPushButton

    from animevault.ui.main_window import MainWindow

    QSettings.setDefaultFormat(QSettings.Format.IniFormat)
    QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, str(tmp_path))
    QSettings("AnimeVault", "AnimeVault").clear()
    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    window.resize(1200, 800)
    window.show()
    app.processEvents()

    button = window.findChild(QPushButton, "settingsButton")
    assert button is not None, "settings button not found"

    result = {"dialog": False, "visible": False}
    loop = QEventLoop()

    def check():
        dialog = window.findChild(QDialog, "settingsPanelDialog")
        result["dialog"] = dialog is not None
        result["visible"] = dialog.isVisible() if dialog is not None else False
        if dialog is not None:
            dialog.reject()
        QTimer.singleShot(0, loop.quit)

    QTimer.singleShot(1200, check)
    QTimer.singleShot(0, button.click)
    loop.exec()
    assert result["dialog"] is True
    assert result["visible"] is True
    window.close()
