"""Redesigned main window: header, tabs, toolbar, search row, grid, sidebar."""

from __future__ import annotations

import logging
import os
import json
import re

logger = logging.getLogger(__name__)
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

from PySide6.QtCore import QSize, Qt, Signal, QSettings, QTimer, QUrl
from PySide6.QtGui import QAction, QKeySequence, QShortcut, QColor, QDesktopServices
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import (
    QAbstractButton,
    QApplication,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QInputDialog,
    QMainWindow,
    QMenu,
    QMessageBox,
    QProgressDialog,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
    QDialog,
)

from animevault.media_types import (
    CATEGORY_LABELS,
    MEDIA_ANIME,
    MEDIA_MANGA,
    MEDIA_MANHWA,
    MEDIA_MANHUA,
    normalize_category,
    type_options,
)
from animevault.models.anime import VALID_STATUSES, Anime
from animevault.models.literature import Literature
from animevault.tiers import TIERS, normalize_tier
from animevault.ui.card_factory import anime_card, literature_card
from animevault.ui.card_grid import CardGrid
from animevault.ui.media_card import MediaCard
from animevault.ui.dashboard_analytics import SummaryKpiCard
from animevault.ui.details_dialog import DetailsDialog
from animevault.ui.add_media_dialog import AddMediaDialog
from animevault.ui.bulk_edit_dialog import BulkEditDialog
from animevault.ui.natural_search_bar import NaturalSearchBar

from animevault.ui.theme import application_stylesheet, apply_theme
from animevault.ui.visual_effects import HoverLiftButton, RadialGradientLabel
from animevault.ui.scroll_animation import ScrollRevealArea

# Services
from animevault.services.backup_service import backup_database, purge_old_backups
from animevault.services.bulk_edit_service import apply_bulk_edit
from animevault.services.natural_language_search import (
    NaturalSearchPlan,
    NaturalSearchResults,
    execute_natural_query,
    parse_natural_query,
    update_condition_value,
)
from animevault.services.cache_service import CacheService
from animevault.services.notification_service import NotificationService
from animevault.services.update_service import UpdateService, view_licenses
from animevault.ui.settings_service import LocalizationService, SettingsService, Settings
from animevault.ui.settings_panel import SettingsPanel
from animevault.ui.liquid_bubble_topbar import LiquidBubbleTopBar
from animevault.ui.frontend_diagnostics import (
    frontend_build_info,
    write_frontend_diagnostic,
)

#: Sort modes offered in the Sort control.
SORT_OPTIONS = [
    ("A-Z", "title"),
    ("Z-A", "title_desc"),
    ("Tier", "tier"),
    ("Episode/Chapter", "episodes"),
    ("Release year", "year"),
    ("Progress", "progress"),
    ("Recent Added", "added"),
    ("Recent updated", "updated"),
]


def _web_bundle_is_complete(bundle: Path) -> bool:
    """Return True only when *bundle* and every local ``./`` asset it references exist."""
    if not bundle.is_file():
        return False
    try:
        html = bundle.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return False
    refs = re.findall(r"""(?:src|href)=["'](\./[^"'?#]+)(?:[?#][^"']*)?["']""", html)
    base_dir = bundle.parent
    return all((base_dir / rel[2:]).is_file() for rel in refs)


class MainWindow(QMainWindow):
    """Top-level window: navigation, search, media grid and analytics."""

    library_changed = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("AnimeVault")
        self.resize(1600, 900)
        self.setMinimumSize(900, 600)
        self.setStyleSheet(application_stylesheet())

        self._bulk_worker = None
        self._shutdown_requested = False
        self._progress_dialog: Optional[QProgressDialog] = None
        self._failed_items: list = []
        self._last_enrichment_stats: dict = {}

        self._category = MEDIA_ANIME
        self._search_text = ""
        self._search_mode = "standard"
        self._natural_search_plan: NaturalSearchPlan | None = None
        self._natural_search_results: NaturalSearchResults | None = None
        self._dashboard_filters: dict | None = None
        self._dashboard_ranking = "title_asc"
        self._media_cache: tuple[list, list] | None = None
        self._filter_status = "All"
        self._filter_type = "All"
        self._filter_tier = "all"
        self._sort_mode = "title"
        self._select_mode = False
        self._settings = QSettings("AnimeVault", "AnimeVault")
        weekend_budget = float(self._settings.value("search/weekend_hours", 0.0, type=float))
        self._weekend_hours = weekend_budget if weekend_budget > 0 else None
        self._cache_service = CacheService()
        self._notification_service = NotificationService()
        self._backup_timer = QTimer(self)
        self._backup_timer.setInterval(60 * 60 * 1000)
        self._backup_timer.timeout.connect(self._maybe_create_scheduled_backup)
        try:
            self._saved_settings = SettingsService().load()
        except Exception:
            logger.exception("Could not load saved settings; using defaults")
            self._saved_settings = Settings()
        self._appearance_preferences = {
            "colors": self._saved_settings.colors,
            "glass": self._saved_settings.glass,
            "animations": self._saved_settings.animations,
            "reduce": self._saved_settings.reduce,
        }
        self._card_effects_preferences = dict(self._saved_settings.cardEffects)
        self._library_preferences = dict(self._saved_settings.library)
        self._glass_cards_enabled = self._settings.value("ui/glass_cards", True, type=bool)
        if os.environ.get("ANIMEVAULT_GLASS_CARDS", "").strip() in {"0", "false", "off"}:
            self._glass_cards_enabled = False
        self._web_selected: list = []
        self._web_view = None
        self._menu_web_view = None
        self._navbar_web_view = None
        self._native_selection_toolbar = None
        self._selection_count_label = None
        self._topbar_available = False
        self._shared_bridge = None
        self._web_view_class = None
        self._franchise_worker = None
        self._franchise_fetch_started = False
        self._franchise_cache_map: dict | None = None
        self._franchise_cache_path = None

        self._build_ui()
        self._build_shortcuts()
        self.set_appearance(
            theme_id=self._saved_settings.themeId,
            accent=self._saved_settings.colors.get("accent", "#a3eee2"),
            secondary=self._saved_settings.colors.get("secondary", "#c7b6ff"),
            bg=self._saved_settings.colors.get("bg", "#0a0c10"),
            surface=self._saved_settings.colors.get("surface", "#121722"),
            text=self._saved_settings.colors.get("text", "#f4f6fb"),
            glass=self._saved_settings.glass,
            animations=self._saved_settings.animations,
            reduce=self._saved_settings.reduce,
        )
        self.set_library_defaults(
            view=self._saved_settings.library.get("view", "Grid"),
            show_progress=self._saved_settings.library.get("progress", True),
            confirm_delete=self._saved_settings.library.get("confirmDelete", True),
            auto_complete=self._saved_settings.library.get("autoComplete", False),
        )
        self.apply_additional_settings(self._saved_settings)
        self._backup_timer.start()
        from animevault.ui.theme import liquid_glass
        self._set_liquid_glass(liquid_glass())

        self.library_changed.connect(self._invalidate_media_cache)
        self.library_changed.connect(self.refresh)
        self.refresh()

    # ── UI construction ────────────────────────────────────────────

    def _build_ui(self) -> None:
        central = QWidget()
        central.setObjectName("centralWidget")
        central.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setCentralWidget(central)
        outer = QVBoxLayout(central)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        dev_url = os.environ.get("ANIMEVAULT_DEV_URL", "").strip()
        web_dist = Path(__file__).parent / "web" / "dist" / "index.html"
        if dev_url or _web_bundle_is_complete(web_dist):
            try:
                from animevault.ui.web_view import AnimeWebView, LibraryBridge
                self._web_view_class = AnimeWebView
                self._shared_bridge = LibraryBridge(self)
            except Exception:
                logger.exception("React toolbar bridge unavailable; using native toolbar")

        navbar = self._build_navbar()
        toolbar = self._build_toolbar()
        header = self._build_header()
        outer.addWidget(navbar)
        outer.addWidget(header)
        outer.addWidget(toolbar)
        self._native_selection_toolbar = self._build_native_selection_toolbar()
        self._native_selection_toolbar.setVisible(False)
        outer.addWidget(self._native_selection_toolbar)
        self._natural_search_bar = NaturalSearchBar(central)
        self._natural_search_bar.condition_removed.connect(self._remove_natural_condition)
        self._natural_search_bar.condition_edit_requested.connect(self._edit_natural_condition)
        self._natural_search_bar.weekend_hours_changed.connect(self._set_weekend_hours)
        outer.addWidget(self._natural_search_bar)
        self._experience_chrome_widgets = (
            navbar, header, toolbar, self._native_selection_toolbar,
            self._natural_search_bar,
        )
        # The single embedded React surface hosts both Library and Dashboard.
        self._stack = QStackedWidget()
        self._stack.setObjectName("mainStack")

        # Library page: poster grid; summary metrics live in the shared top header.
        library_page = QWidget()
        library_page.setObjectName("libraryPage")
        body = QHBoxLayout(library_page)
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        self._body = body
        self._grid = CardGrid()
        self._grid.set_view_mode(getattr(self._topbar, "_current_view", "Grid"))
        self._library_surface = QStackedWidget()
        self._library_surface.addWidget(self._grid)
        dev_url = os.environ.get("ANIMEVAULT_DEV_URL", "").strip()
        web_dist = Path(__file__).parent / "web" / "dist" / "index.html"
        if dev_url or _web_bundle_is_complete(web_dist):
            try:
                from animevault.ui.web_view import AnimeWebView
                self._web_view_class = AnimeWebView
                if self._shared_bridge is None:
                    from animevault.ui.web_view import LibraryBridge
                    self._shared_bridge = LibraryBridge(self)
                self._web_view = AnimeWebView(self, bridge=self._shared_bridge, surface="library")
                self._web_view.loadFinished.connect(self._on_library_web_load_finished)
                self._library_surface.addWidget(self._web_view)
                self._library_surface.setCurrentWidget(self._web_view)
            except Exception:
                logger.exception("Glass library unavailable; using native card grid")
                self._web_view = None
        if self._web_view is None:
            fallback_reason = (
                "WebView bundle missing"
                if not dev_url and not _web_bundle_is_complete(web_dist)
                else "WebView initialization failed"
            )
            self._log_native_renderer(web_dist, fallback_reason)
        self._refresh_selection_toolbar()
        body.addWidget(self._library_surface, 1)

        self._stack.addWidget(library_page)  # page 0
        self._dashboard = None

        outer.addWidget(self._stack, 1)

        central.installEventFilter(self)
        # Overview has been removed from the visible library layout; its compact
        # summary values are now part of the shared header strip.

    def _on_library_web_load_finished(self, loaded: bool) -> None:
        if loaded:
            self._apply_settings_to_library_web()
            return
        if self._web_view is None:
            return
        failed_view = self._web_view
        self._library_surface.setCurrentWidget(self._grid)
        self._web_view = None
        failed_view.hide()
        failed_view.deleteLater()
        self._apply_experience_visibility()
        bundle = Path(__file__).parent / "web" / "dist" / "index.html"
        self._log_native_renderer(bundle, "WebView page load failed")
        self.refresh()

    @staticmethod
    def _log_native_renderer(bundle: Path, reason: str) -> None:
        build_id = "unavailable"
        build_timestamp = "unavailable"
        if bundle.is_file():
            try:
                info = frontend_build_info(bundle)
            except (OSError, UnicodeError):
                logger.exception("Could not inspect failed frontend bundle: %s", bundle)
            else:
                build_id = str(info["build_id"])
                build_timestamp = str(info["build_timestamp"])
        message = (
            "Frontend: Native Qt card grid; "
            f"Loaded bundle: {bundle.resolve()}; "
            f"Build identifier: {build_id}; "
            f"Build timestamp: {build_timestamp}; "
            f"Tier presentation: enabled (Qt fallback); Reason: {reason}"
        )
        write_frontend_diagnostic(message)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
    def closeEvent(self, event) -> None:  # noqa: N802
        """Safely cancel enrichment before destroying the main window."""
        worker = getattr(self, "_bulk_worker", None)

        if worker is not None:
            if worker.isRunning():
                self._shutdown_requested = True

                progress = getattr(self, "_progress_dialog", None)
                if progress is not None:
                    progress.setLabelText(
                        "Cancellation requested. Waiting for active tasks "
                        "to finish safely..."
                    )
                    progress.setCancelButton(None)

                try:
                    worker.cancel()
                except Exception:
                    logger.exception(
                        "Could not cancel bulk worker during shutdown"
                    )

                event.ignore()
                return

            worker.wait()
            worker.deleteLater()
            self._bulk_worker = None

        super().closeEvent(event)

    def _build_header(self) -> QWidget:
        from animevault.ui.bubble_nav_header import BubbleNavHeader

        categories = [
            (c, CATEGORY_LABELS[c])
            for c in (MEDIA_ANIME, MEDIA_MANGA, MEDIA_MANHWA, MEDIA_MANHUA)
        ]
        header = BubbleNavHeader(
            categories,
            initial_category=self._category,
            on_category_changed=self._on_category_changed,
            on_settings_clicked=self._show_settings_panel,
            parent=self,
        )
        self._nav_buttons = header.nav_buttons
        self._header = header
        return header

    def _build_toolbar(self) -> QWidget:
        # Native PySide6 Bubble toolbar; no duplicate legacy toolbar/search widgets.
        topbar = LiquidBubbleTopBar(
            tier_options=["All", *list(TIERS)],
            sort_options=SORT_OPTIONS,
            initial_category=self._category,
            parent=self,
        )
        self._topbar = topbar
        self._summary_kpis = topbar.summary_pills
        self._add_button = topbar.add_button
        self._search_field = topbar.search_field
        self._filter_combo = topbar.tier_combo
        self._status_combo = topbar.status_combo
        self._type_combo = topbar.format_combo
        self._sort_combo = topbar.sort_combo
        self._delete_button = topbar.delete_button
        self._retry_failed_button = topbar.retry_button
        self._select_button = topbar.select_button

        topbar.recommendations_requested.connect(self._show_recommendations)
        topbar.dashboard_requested.connect(self._show_dashboard)
        topbar.add_requested.connect(self._on_add)
        topbar.delete_requested.connect(self._on_delete_selected)
        topbar.selection_mode_requested.connect(self._on_select_toggled)
        topbar.fetch_missing_requested.connect(lambda: self._on_bulk_enrich(False))
        topbar.retry_failed_requested.connect(self._retry_failed_enrichment)

        topbar.help_action.connect(
            lambda action: self._show_readme() if action == "open_readme" else
            self._show_developer_profile() if action == "developer_profile" else
            self._show_shortcuts() if action == "keyboard_shortcuts" else None
        )
        topbar.category_requested.connect(self._on_category_changed)
        topbar.view_changed.connect(self._on_view_changed)
        topbar.filters_reset.connect(self._reset_filters_from_topbar)

        topbar.upload_action.connect(
            lambda kind: self._on_import_xlsx() if kind == "xlsx" else
            self._on_import_csv() if kind == "csv" else
            self._on_import_sql() if kind == "sql" else None
        )
        topbar.export_action.connect(
            lambda kind: self._on_export(kind) if kind in {"csv", "xlsx", "ods", "sql"} else None
        )

        topbar.search_changed.connect(self._on_search_changed)
        topbar.search_submitted.connect(self._on_natural_search_submitted)
        topbar.search_cleared.connect(self._on_search_cleared)
        topbar.search_mode_changed.connect(self._on_search_mode_changed)
        topbar.tier_changed.connect(self._on_filter_tier_changed)
        topbar.status_changed.connect(self._on_filter_status_changed)
        topbar.media_format_changed.connect(self._on_filter_type_changed)
        topbar.sort_changed.connect(
            lambda value: self._on_sort_changed(self._sort_combo.findData(value))
        )
        topbar.set_category(self._category)
        saved_view = self._saved_settings.library.get("view", "Grid")
        topbar.set_view_mode(saved_view, emit=False)
        grid = getattr(self, "_grid", None)
        if grid is not None:
            grid.set_view_mode(saved_view)
        return topbar

    def _build_native_selection_toolbar(self) -> QWidget:
        toolbar = QWidget()
        toolbar.setObjectName("selectionToolbar")
        toolbar.setStyleSheet(
            "QWidget#selectionToolbar { background: rgba(25, 31, 46, 225); "
            "border-bottom: 1px solid rgba(255,255,255,35); }"
        )
        row = QHBoxLayout(toolbar)
        row.setContentsMargins(16, 5, 16, 5)
        row.setSpacing(7)
        self._selection_count_label = QLabel("Selection mode: ON · Selected: 0")
        row.addWidget(self._selection_count_label)
        row.addStretch(1)

        self._select_all_button = QPushButton("Select All")
        self._select_all_button.clicked.connect(self._select_all_displayed)
        row.addWidget(self._select_all_button)
        self._clear_selection_button = QPushButton("Clear Selection")
        self._clear_selection_button.clicked.connect(self._clear_selection)
        row.addWidget(self._clear_selection_button)
        self._bulk_edit_button = QPushButton("Bulk Edit")
        self._bulk_edit_button.setEnabled(False)
        self._bulk_edit_button.clicked.connect(self._on_bulk_edit_selected)
        row.addWidget(self._bulk_edit_button)
        self._selection_delete_button = QPushButton("Delete Selected")
        self._selection_delete_button.setEnabled(False)
        self._selection_delete_button.clicked.connect(self._on_delete_selected)
        row.addWidget(self._selection_delete_button)
        cancel = QPushButton("Cancel Selection")
        cancel.clicked.connect(lambda: self._on_select_toggled(False))
        row.addWidget(cancel)
        return toolbar

    def _build_navbar(self) -> QWidget:
        # Category navigation is owned by the existing native MainWindow header.
        placeholder = QWidget()
        placeholder.setFixedHeight(0)
        return placeholder

    def _set_menu_bar_height(self, height: int) -> None:
        if self._menu_web_view is not None:
            self._menu_web_view.setFixedHeight(max(60, min(560, int(height))))

    def _build_native_toolbar(self) -> QWidget:
        toolbar = QWidget()
        toolbar.setObjectName("toolBar")
        toolbar.setFixedHeight(44)
        row = QHBoxLayout(toolbar)
        row.setContentsMargins(18, 5, 18, 5)
        row.setSpacing(6)

        tools_btn = QPushButton("Tools")
        tools_btn.setObjectName("toolButton")
        tools_menu = QMenu(tools_btn)
        dashboard_action = tools_menu.addAction("Library Dashboard")
        fetch_missing = tools_menu.addAction("Fetch Missing Data")
        refresh_all = tools_menu.addAction("Refresh Anime Data")
        tools_menu.addSeparator()
        cloud_sync = tools_menu.addAction("Cloud Sync…")
        tools_btn.setMenu(tools_menu)
        row.addWidget(tools_btn)

        rec_btn = HoverLiftButton("🎯 Recommendations")
        rec_btn.setObjectName("primaryButton")
        rec_btn.setToolTip("Open the recommendations panel")
        rec_btn.clicked.connect(self._show_recommendations)
        row.addWidget(rec_btn)

        help_btn = QPushButton("About AnimeVault")
        help_btn.setObjectName("toolButton")

        help_menu = QMenu(help_btn)
        doc_action = help_menu.addAction("Documentation (README)")
        developer_action = help_menu.addAction("Developer Profile")

        doc_action.triggered.connect(self._show_readme)
        developer_action.triggered.connect(self._show_developer_profile)

        help_btn.setMenu(help_menu)
        row.addWidget(help_btn)

        row.addSpacing(14)

        upload_btn = QPushButton("⇧  Upload")
        upload_btn.setObjectName("toolButton")
        upload_menu = QMenu(upload_btn)
        upload_xlsx = upload_menu.addAction("Import Excel (.xlsx)…")
        upload_csv = upload_menu.addAction("Import CSV (.csv)…")
        upload_sql = upload_menu.addAction("Import SQL Dump (.sql)…")
        upload_btn.setMenu(upload_menu)
        row.addWidget(upload_btn)

        export_btn = QPushButton("⤓  Export")
        export_btn.setObjectName("toolButton")
        export_menu = QMenu(export_btn)
        export_csv_btn = export_menu.addAction("Export to CSV…")
        export_xlsx_btn = export_menu.addAction("Export to Excel (.xlsx)…")
        export_ods_btn = export_menu.addAction("Export to OpenDocument (.ods)…")
        export_sql_btn = export_menu.addAction("Export to SQL Dump…")
        export_btn.setMenu(export_menu)
        row.addWidget(export_btn)

        self._delete_button = QPushButton("🗑  Delete")
        self._delete_button.setObjectName("dangerButton")
        self._delete_button.setEnabled(False)
        self._delete_button.clicked.connect(self._on_delete_selected)
        row.addWidget(self._delete_button)

        self._select_button = QPushButton("✓  Select")
        self._select_button.setObjectName("toolButton")
        self._select_button.setCheckable(True)
        self._select_button.toggled.connect(self._on_select_toggled)
        row.addWidget(self._select_button)

        fetch_btn = QPushButton("⟳  Fetch Missing Data")
        fetch_btn.setObjectName("toolButton")
        fetch_btn.clicked.connect(lambda: self._on_bulk_enrich(False))
        row.addWidget(fetch_btn)

        self._retry_failed_button = QPushButton("↻  Retry Failed")
        self._retry_failed_button.setObjectName("toolButton")
        self._retry_failed_button.setEnabled(False)
        self._retry_failed_button.clicked.connect(self._retry_failed_enrichment)
        row.addWidget(self._retry_failed_button)

        row.addStretch()

        # Note: File menu items (Import/Export/Backup/Quit) were removed per
        # user requirements. Tools, Help, Recommendations, Upload, Export,
        # Delete, Select, Fetch Missing Data, Retry Failed are the remaining
        # toolbar controls (defined above).

        return toolbar

    def _build_search_row(self) -> QWidget:
        # Search and filters are integrated into LiquidBubbleTopBar.
        placeholder = QWidget()
        placeholder.setFixedHeight(0)
        return placeholder

    def _populate_tier_filter(self) -> None:
        """Fill the tier filter with SSS→F plus Unassigned (never alphabetical)."""
        current = self._filter_combo.currentText()
        self._filter_combo.blockSignals(True)
        self._filter_combo.clear()
        self._filter_combo.addItem("All")
        for tier in TIERS:
            self._filter_combo.addItem(tier)
        self._filter_combo.addItem("Unassigned")
        index = self._filter_combo.findText(current)
        self._filter_combo.setCurrentIndex(max(0, index))
        self._filter_combo.blockSignals(False)

    def _populate_type_filter(self) -> None:
        """Type options depend on the active category.

        Always resets the selection to "All" — a leftover filter from the
        previous tab would otherwise hide every record on the new one.
        """
        topbar = getattr(self, "_topbar", None)
        if topbar is not None:
            topbar.set_filter_options(media_format=topbar.type_options_for(self._category))
            topbar.set_filter_values(media_format="all")
            self._filter_type = "All"
            return
        self._type_combo.blockSignals(True)
        self._type_combo.clear()
        self._type_combo.addItems(type_options(self._category))
        self._type_combo.setCurrentIndex(0)
        self._filter_type = "All"
        self._type_combo.blockSignals(False)

    def _build_shortcuts(self) -> None:
        QShortcut(QKeySequence("Ctrl+K"), self, activated=self._focus_search)
        QShortcut(QKeySequence("Ctrl+F"), self, activated=self._focus_search)

    # ── Card wiring ────────────────────────────────────────────────

    def _apply_cards(self, cards: list) -> None:
        if self._web_view is not None:
            # The sorted/filtered models come from Python; React is display-only.
            self._web_view.bridge.replace_library([card.item for card in cards])
            self._delete_button.setEnabled(bool(self._web_selected))
            self._refresh_selection_toolbar()
            return
        for card in cards:
            card.set_effects_reduced(
                self._appearance_preferences.get("reduce", False)
                or not self._appearance_preferences.get("animations", True)
            )
            card.set_holographic_enabled(
                self._card_effects_preferences.get("holographic", True)
            )
            card.details_requested.connect(self._on_details)
            card.edit_requested.connect(self._on_edit)
            card.refresh_requested.connect(self._on_refresh_one)
            card.deleted.connect(self._on_delete_one)
            card.selection_changed.connect(self._on_card_selected)
            card.set_select_mode(self._select_mode)
        self._grid.set_cards(cards)
        self._refresh_selection_toolbar()

    def _on_web_selection_mode_changed(self, enabled: bool) -> None:
        self._select_mode = bool(enabled)
        button = getattr(self, "_select_button", None)
        if button is not None:
            previous = button.blockSignals(True)
            button.setChecked(self._select_mode)
            button.setText("✓  Selecting" if self._select_mode else "✓  Select")
            button.blockSignals(previous)
        for card in getattr(self._grid, "cards", []):
            card.set_select_mode(self._select_mode)
        self._refresh_selection_toolbar()

    def _on_web_selection_changed(self, selected: list) -> None:
        self._web_selected = list(selected)
        self._delete_button.setEnabled(bool(self._web_selected))
        self._refresh_selection_toolbar()

    def _on_card_selected(self, _item, _selected) -> None:
        """Enable the toolbar Delete button once anything is selected."""
        selected = any(c.is_selected() for c in self._grid.cards)
        self._delete_button.setEnabled(selected)
        self._refresh_selection_toolbar()

    def _selected_records(self) -> list:
        if self._web_view is not None:
            return list(self._web_selected)
        return [card.item for card in self._grid.cards if card.is_selected()]

    def _refresh_selection_toolbar(self) -> None:
        toolbar = getattr(self, "_native_selection_toolbar", None)
        if toolbar is None:
            return
        is_native = getattr(self, "_web_view", None) is None
        toolbar.setVisible(is_native and self._select_mode)
        selected_count = len(self._selected_records()) if hasattr(self, "_grid") else 0
        label = getattr(self, "_selection_count_label", None)
        if label is not None:
            label.setText(f"Selection mode: ON · Selected: {selected_count}")
        bulk_button = getattr(self, "_bulk_edit_button", None)
        delete_button = getattr(self, "_selection_delete_button", None)
        if bulk_button is not None:
            bulk_button.setEnabled(selected_count > 0)
        if delete_button is not None:
            delete_button.setEnabled(selected_count > 0)

    def _select_all_displayed(self) -> None:
        if self._web_view is not None:
            record_keys = [
                card["id"] for card in json.loads(self._web_view.bridge.getLibrary())
            ]
            self._web_view.bridge.setSelectedMany(json.dumps(record_keys), True)
            return
        for card in self._grid.cards:
            card.set_selected(True)
        self._refresh_selection_toolbar()

    def _clear_selection(self) -> None:
        if self._web_view is not None:
            self._web_view.bridge.clearSelected()
            return
        for card in self._grid.cards:
            card.set_selected(False)
        self._refresh_selection_toolbar()

    # ── State changes ──────────────────────────────────────────────

    def _on_category_changed(self, category: str) -> None:
        if category == self._category and self._dashboard_filters is None:
            return
        self._clear_dashboard_query()
        self._category = category
        for button in self._nav_buttons.values():
            button.blockSignals(True)
        try:
            for cat, button in self._nav_buttons.items():
                button.setChecked(cat == category)
        finally:
            for button in self._nav_buttons.values():
                button.blockSignals(False)
        self._search_field.setPlaceholderText(
            f"Search {CATEGORY_LABELS[category]}..."
        )
        self._add_button.setText(f"＋  Add {CATEGORY_LABELS[category]}")
        if getattr(self, "_topbar", None) is not None:
            self._topbar.set_category(category)
        self._populate_type_filter()
        if self._shared_bridge is not None:
            self._shared_bridge.categoryChanged.emit(category)
        self.refresh()

    def _on_search_changed(self, text: str) -> None:
        if self._search_mode != "standard":
            return
        self._clear_dashboard_query()
        self._search_text = text
        self.refresh()

    def _on_search_mode_changed(self, mode: str) -> None:
        self._clear_dashboard_query()
        self._search_mode = "natural" if mode == "natural" else "standard"
        self._natural_search_plan = None
        self._natural_search_results = None
        if self._search_mode == "standard":
            self._search_text = self._search_field.text()
        self.refresh()

    def _on_natural_search_submitted(self, query: str) -> None:
        if self._search_mode != "natural":
            return
        if not query.strip():
            self._on_search_cleared()
            return
        self._search_text = query.strip()
        self._natural_search_plan = parse_natural_query(
            self._search_text,
            default_category=self._category,
            weekend_hours=self._weekend_hours,
        )
        self.refresh()

    def _on_search_cleared(self) -> None:
        if self._search_mode != "natural":
            return
        self._search_text = ""
        self._natural_search_plan = None
        self._natural_search_results = None
        self.refresh()

    def _remove_natural_condition(self, index: int) -> None:
        plan = self._natural_search_plan
        if plan is None or not 0 <= index < len(plan.conditions):
            return
        removed = plan.conditions.pop(index)
        if removed.field == "similarity":
            plan.intent = "filter"
            plan.reference_title = None
        plan.errors.clear()
        plan.warnings.clear()
        self.refresh()

    def _edit_natural_condition(self, index: int) -> None:
        plan = self._natural_search_plan
        if plan is None or not 0 <= index < len(plan.conditions):
            return
        condition = plan.conditions[index]
        if condition.field == "similarity":
            current_value = str(condition.value)
        elif isinstance(condition.value, (tuple, list)):
            current_value = ", ".join(map(str, condition.value))
        else:
            current_value = str(condition.value)
        value, accepted = QInputDialog.getText(
            self,
            "Edit Search Condition",
            f"{condition.label}:",
            text=current_value,
        )
        if not accepted:
            return
        try:
            if condition.field == "similarity":
                reference = value.strip()
                if not reference:
                    raise ValueError("A reference title is required.")
                plan.reference_title = reference
                from dataclasses import replace

                plan.conditions[index] = replace(condition, value=reference)
            else:
                update_condition_value(plan, index, value)
        except (ValueError, TypeError) as exc:
            QMessageBox.warning(self, "Invalid Search Condition", str(exc))
            return
        self.refresh()

    def _set_weekend_hours(self, hours: float) -> None:
        self._weekend_hours = float(hours) if hours > 0 else None
        self._settings.setValue("search/weekend_hours", float(hours))
        if self._natural_search_plan is not None and self._natural_search_plan.intent == "weekend":
            self._natural_search_plan.weekend_hours = self._weekend_hours
            self.refresh()

    def _invalidate_media_cache(self) -> None:
        self._media_cache = None

    def _on_filter_tier_changed(self, text: str) -> None:
        self._clear_dashboard_query()
        self._filter_tier = "all" if text == "All" else text
        self.refresh()

    def _on_filter_status_changed(self, text: str) -> None:
        self._clear_dashboard_query()
        self._filter_status = text
        self.refresh()

    def _on_filter_type_changed(self, text: str) -> None:
        self._clear_dashboard_query()
        self._filter_type = text
        self.refresh()

    def _on_sort_changed(self, index: int) -> None:
        self._sort_mode = self._sort_combo.itemData(index) or "title"
        self.refresh()

    def _on_view_changed(self, mode: str) -> None:
        self._apply_library_view(mode, persist=True)

    def _reset_filters_from_topbar(self) -> None:
        self._clear_dashboard_query()
        self._search_text = ""
        self._search_mode = "standard"
        self._filter_status = "All"
        self._filter_tier = "all"
        self._filter_type = "All"
        self._sort_mode = "title"
        self._natural_search_plan = None
        self._natural_search_results = None
        grid = getattr(self, "_grid", None)
        if grid is not None and hasattr(grid, "set_view_mode"):
            grid.set_view_mode("Grid")
        self.refresh()

    def _show_shortcuts(self) -> None:
        QMessageBox.information(
            self,
            "Keyboard Shortcuts",
            "Press / to focus search.\n"
            "Esc closes menus and dialogs.\n"
            "Use Tools for imports, exports, fetch missing data, and the dashboard.",
        )

    def _focus_search(self) -> None:
        self._search_field.setFocus()
        self._search_field.selectAll()

    def _on_select_toggled(self, enabled: bool) -> None:
        self._select_mode = bool(enabled)
        topbar = getattr(self, "_topbar", None)
        if topbar is not None:
            topbar.set_selection_mode(self._select_mode)
        if self._web_view is not None:
            self._web_view.bridge.setSelectionMode(self._select_mode)
            self._delete_button.setEnabled(False)
            self._refresh_selection_toolbar()
            return
        for card in self._grid.cards:
            card.set_select_mode(self._select_mode)
            if not self._select_mode:
                card.set_selected(False)
        self._delete_button.setEnabled(
            self._select_mode and any(c.is_selected() for c in self._grid.cards)
        )
        self._refresh_selection_toolbar()

    # ── Data loading ───────────────────────────────────────────────

    def _load_items(self) -> tuple[list, list]:
        """Return (items for current category, all anime, all literature)."""
        if self._media_cache is None:
            self._media_cache = (Anime.all(), Literature.all())
        animes, literature = self._media_cache
        animes = list(animes)
        literature = list(literature)

        if self._dashboard_filters is not None:
            from animevault.ui.dashboard_stats import filter_dashboard_records
            from animevault.ui.web_view import dashboard_records

            all_records = [*animes, *literature]
            matching_ids = {
                row["id"]
                for row in filter_dashboard_records(
                    dashboard_records(all_records),
                    self._dashboard_filters,
                )
            }
            items = [
                item for item in all_records
                if f"{'anime' if isinstance(item, Anime) else item.category}:{item.id}" in matching_ids
            ]
            self._natural_search_results = None
        elif self._search_mode == "natural" and self._natural_search_plan is not None:
            all_records = [*animes, *literature]
            self._natural_search_results = execute_natural_query(
                all_records,
                self._natural_search_plan,
                weekend_hours=self._weekend_hours,
            )
            items = list(self._natural_search_results.items)
        elif self._category == MEDIA_ANIME:
            self._natural_search_results = None
            items = list(animes)
        else:
            self._natural_search_results = None
            items = [
                item for item in literature if item.category == self._category
            ]

        if self._dashboard_filters is None:
            query = self._search_text.strip().casefold()
            if self._search_mode == "standard" and query:
                items = [
                    i for i in items
                    if query in i.title.casefold()
                    or query in (getattr(i, "title_ja", "") or "").casefold()
                    or query in (getattr(i, "title_native", "") or "").casefold()
                ]

            if self._filter_status != "All":
                items = [i for i in items if i.status == self._filter_status]

            if self._filter_tier != "all":
                if self._filter_tier == "Unassigned":
                    items = [i for i in items if not i.tier]
                else:
                    items = [i for i in items if i.tier == self._filter_tier]

            if self._filter_type != "All":
                wanted = self._filter_type
                items = [
                    item for item in items
                    if (
                        (getattr(item, "media_type", "") or "").upper() == wanted.upper()
                        if isinstance(item, Anime)
                        else (getattr(item, "format", "") or "").upper() == wanted.upper()
                        or getattr(item, "category", "") == wanted.lower()
                    )
                ]

        if not (
            self._search_mode == "natural"
            and self._natural_search_plan is not None
            and self._natural_search_plan.sort_field is not None
        ):
            items = self._sort_items(items)
        if self._natural_search_results is not None:
            self._natural_search_results.items = list(items)
            visible_keys = {
                f"{'anime' if isinstance(item, Anime) else item.category}:{item.id}"
                for item in items
            }
            self._natural_search_results.explanations = {
                key: value
                for key, value in self._natural_search_results.explanations.items()
                if key in visible_keys
            }
        return items, animes, literature

    def _sort_items(self, items: list) -> list:
        from animevault.ui.media_sort import sort_media_items

        return sort_media_items(items, self._sort_mode)

    def refresh(self) -> None:
        """Reload library data, update header summaries, and refresh analytics."""
        items, animes, literature = self._load_items()

        grouped_cards = None
        if (
            self._franchise_cache_map is not None
            and self._category == MEDIA_ANIME
        ):
            from animevault.franchise import build_cards

            grouped_cards = build_cards(items, self._franchise_cache_map)

        if self._web_view is not None:
            # The React surface still renders individual cards; grouping is a
            # native-grid feature until the frontend supports group cards.
            self._web_view.bridge.replace_library(items)
            self._delete_button.setEnabled(bool(self._web_selected))
            self._refresh_selection_toolbar()
        else:
            if grouped_cards is not None:
                cards = self._native_cards_from_grouped(grouped_cards)
            else:
                if self._category == MEDIA_ANIME:
                    cards = [anime_card(i) for i in items]
                else:
                    cards = [literature_card(i) for i in items]
            self._apply_cards(cards)
        self._update_header_summary(animes, literature)

        if self._dashboard is not None:
            self._dashboard.refresh(animes, literature)
        language = getattr(getattr(self, "_saved_settings", None), "language", {}).get("lang", "en")
        catalog = LocalizationService.get_catalog(language)
        if self._search_mode == "natural":
            self._natural_search_bar.set_search_state(
                self._natural_search_plan,
                self._natural_search_results,
                catalog=catalog,
                weekend_hours=self._weekend_hours,
            )
        else:
            self._natural_search_bar.set_search_state(None, None, catalog=catalog)
        self._apply_native_localization()
        self._ensure_franchise_fetch()

    def _native_cards_from_grouped(self, grouped_cards: list) -> list:
        """Convert grouped franchise cards into native Qt cards."""
        from animevault.ui.franchise_card import FranchiseCard

        records = []
        if self._media_cache is not None:
            records = list(self._media_cache[0] or [])
        by_id = {record.id: record for record in records if getattr(record, "id", None) is not None}
        cards: list = []
        for card in grouped_cards or []:
            if not isinstance(card, dict):
                continue
            member_ids = [int(value) for value in (card.get("record_ids") or []) if value is not None]
            members = [by_id[value] for value in member_ids if value in by_id]
            if len(members) >= 2:
                cards.append(FranchiseCard(members, card))
                continue
            record_id = card.get("record_id")
            record = by_id.get(int(record_id)) if record_id is not None else None
            if record is None and card.get("members"):
                first = card["members"][0]
                candidate = first.get("record_id")
                if candidate is not None:
                    record = by_id.get(int(candidate))
            if record is not None:
                cards.append(anime_card(record))
        return cards

    def _ensure_franchise_fetch(self) -> None:
        """Fetch AniList relations in the background and refresh when ready."""
        if self._web_view is not None:
            return
        if self._franchise_fetch_started:
            return
        if self._franchise_cache_map is not None:
            return
        records = []
        if self._media_cache is not None:
            records = list(self._media_cache[0] or [])
        if not records:
            return
        try:
            from animevault.franchise import franchise_cache_path, load_cache
            from animevault.services.workers import FranchiseFetchWorker

            self._franchise_cache_path = str(franchise_cache_path())
            self._franchise_cache_map = load_cache(self._franchise_cache_path)
            self._franchise_fetch_started = True
            worker = FranchiseFetchWorker(records, self._franchise_cache_path, parent=self)
            worker.cardsReady.connect(self._on_franchise_cards_ready)
            self._franchise_worker = worker
            worker.start()
        except Exception:
            logger.exception("Could not start franchise relation worker")
            self._franchise_cache_map = None
            self._franchise_fetch_started = False

    def _on_franchise_cards_ready(self, cards: list, error: str) -> None:
        """Apply worker results on the GUI thread."""
        if error:
            # A network failure must not silently ungroup against stale relations.
            self._franchise_cache_map = None
            self.refresh()
            return
        if not cards:
            self._franchise_cache_map = None
            self.refresh()
            return
        try:
            from animevault.franchise import load_cache

            self._franchise_cache_map = load_cache(self._franchise_cache_path) or {}
            self.refresh()
        except Exception:
            logger.exception("Could not load franchise relation cache")
            self._franchise_cache_map = None
            self.refresh()

    def _update_header_summary(self, animes, literature) -> None:
        # Populate KPI values from real model records on every refresh.
        statuses = Counter(str(getattr(item, "status", "") or "").casefold() for item in animes)
        counts = Counter(str(getattr(item, "category", "") or "").casefold() for item in literature)
        lit_statuses = Counter(
            (
                str(getattr(item, "category", "") or "").casefold(),
                str(getattr(item, "status", "") or "").casefold(),
            )
            for item in literature
        )
        values = {
            "anime_total": len(animes),
            "anime_watching": statuses["watching"],
            "anime_completed": statuses["completed"],
            "anime_planned": statuses["plan_to_watch"],
            "manga_total": counts[MEDIA_MANGA],
            "manhwa_total": counts[MEDIA_MANHWA],
            "manhua_total": counts[MEDIA_MANHUA],
            "manga_reading": lit_statuses[(MEDIA_MANGA, "watching")],
            "manga_completed": lit_statuses[(MEDIA_MANGA, "completed")],
            "manga_planned": lit_statuses[(MEDIA_MANGA, "plan_to_watch")],
            "manhwa_reading": lit_statuses[(MEDIA_MANHWA, "watching")],
            "manhwa_completed": lit_statuses[(MEDIA_MANHWA, "completed")],
            "manhwa_planned": lit_statuses[(MEDIA_MANHWA, "plan_to_watch")],
            "manhua_reading": lit_statuses[(MEDIA_MANHUA, "watching")],
            "manhua_completed": lit_statuses[(MEDIA_MANHUA, "completed")],
            "manhua_planned": lit_statuses[(MEDIA_MANHUA, "plan_to_watch")],
        }
        if getattr(self, "_topbar", None) is not None:
            self._topbar.set_summary(values)

    def _on_add(self) -> None:
        dialog = AddMediaDialog(self._category, self)
        self._apply_native_localization(dialog)
        if dialog.exec() == AddMediaDialog.DialogCode.Accepted:
            self.library_changed.emit()
            for item in getattr(dialog, "result_items", []):
                self._notify_tier_evolution(item, None, getattr(item, "tier", None))

    def _on_bulk_edit_selected(self) -> None:
        selected = self._selected_records()
        if not selected:
            return

        dialog = BulkEditDialog(selected, self)
        self._apply_native_localization(dialog)
        if dialog.exec() != BulkEditDialog.DialogCode.Accepted:
            return

        confirmation = QMessageBox.question(
            self,
            "Confirm Bulk Edit",
            f"Set {dialog.property_name.replace('_', ' ').title()} to "
            f'"{dialog.value_combo.currentText()}" for {len(selected)} selected items?\n\n'
            f"{dialog.category_summary}\n\n"
            "Only status will change; progress and other personal data will be preserved.",
            QMessageBox.StandardButton.Cancel | QMessageBox.StandardButton.Yes,
            QMessageBox.StandardButton.Cancel,
        )
        if confirmation != QMessageBox.StandardButton.Yes:
            return

        try:
            result = apply_bulk_edit(selected, dialog.property_name, dialog.value)
        except Exception as exc:
            logger.exception("Could not apply bulk edit")
            QMessageBox.critical(
                self,
                "Bulk Edit Failed",
                f"Could not apply the requested update.\n\n{type(exc).__name__}: {exc}",
            )
            return

        scroll_bar = None
        previous_scroll = 0
        if self._web_view is None:
            scroll_bar = self._grid.verticalScrollBar()
            previous_scroll = scroll_bar.value()
        self._on_select_toggled(False)

        if result.updated:
            self.library_changed.emit()
            if scroll_bar is not None:
                QTimer.singleShot(
                    0, lambda bar=scroll_bar, value=previous_scroll: bar.setValue(value)
                )

        summary = (
            f"Successfully updated: {len(result.updated)}\n"
            f"Already had this value: {len(result.unchanged)}\n"
            f"Duplicate selections skipped: {result.duplicate_count}\n"
            f"Failed: {len(result.failures)}"
        )
        message = QMessageBox(self)
        message.setWindowTitle("Bulk Edit Complete")
        message.setText(summary)
        if result.failures:
            message.setDetailedText("\n".join(
                f"{failure.title} ({failure.record_key}): {failure.reason}"
                for failure in result.failures
            ))
        message.exec()

    def _on_details(self, item) -> None:
        from animevault.ui.franchise_card import (
            FranchiseCard,
            FranchiseSeasonsDialog,
        )

        if isinstance(item, FranchiseCard):
            dialog = FranchiseSeasonsDialog(item.member_records, self)
            self._apply_native_localization(dialog)
            dialog.delete_requested.connect(
                lambda: self._delete_franchise_members(item.member_records)
            )
            dialog.exec()
            return
        dialog = DetailsDialog(item, self)
        self._apply_native_localization(dialog)
        dialog.exec()

    def _on_edit(self, item) -> None:
        from animevault.ui.franchise_card import FranchiseCard

        if isinstance(item, FranchiseCard):
            self._on_details(item)
            return
        previous_tier = normalize_tier(getattr(item, "tier", None))
        dialog = AddMediaDialog(self._category, self, existing=item)
        self._apply_native_localization(dialog)
        if dialog.exec() == AddMediaDialog.DialogCode.Accepted:
            self.library_changed.emit()
            self._notify_tier_evolution(
                item, previous_tier, getattr(item, "tier", None)
            )

    def _notify_tier_evolution(self, item, old_tier, new_tier) -> None:
        """Send a tier effect only for an intentional, persisted user change."""
        old_tier = normalize_tier(old_tier)
        new_tier = normalize_tier(new_tier)
        if new_tier is None or old_tier == new_tier or item.id is None:
            return
        effects = self._card_effects_preferences
        if not (effects.get("tierReveal", True) or effects.get("tierEvolution", True)):
            return
        if (
            not self._appearance_preferences.get("animations", True)
            or self._appearance_preferences.get("reduce", False)
        ):
            return

        media_type = (
            MEDIA_ANIME
            if isinstance(item, Anime)
            else normalize_category(getattr(item, "category", ""))
        )
        record_key = f"{media_type}:{item.id}"
        event = json.dumps({
            "recordId": record_key,
            "oldTier": old_tier,
            "newTier": new_tier,
            "title": str(getattr(item, "title", "") or ""),
        }, ensure_ascii=False)
        if self._web_view is not None and self._shared_bridge is not None:
            self._shared_bridge.tierEvolutionRequested.emit(event)
            return

        for card in getattr(self._grid, "cards", []):
            if card.kind == media_type and getattr(card.item, "id", None) == item.id:
                card.play_tier_evolution(new_tier)
                if effects.get("sound", False):
                    QApplication.beep()
                break

    def _on_refresh_one(self, item) -> None:
        self.library_changed.emit()

    # ── Delete ─────────────────────────────────────────────────────

    def _on_delete_one(self, item) -> None:
        from animevault.ui.franchise_card import FranchiseCard

        if isinstance(item, FranchiseCard):
            self._delete_franchise_members(item.member_records)
            return
        name = item.title
        confirm = self._settings.value("library/confirm_delete", True, type=bool)
        if confirm:
            reply = QMessageBox.question(
                self,
                "Delete",
                f'Delete "{name}"?\n\nThis will remove it from your library.',
                QMessageBox.StandardButton.Cancel | QMessageBox.StandardButton.Yes,
                QMessageBox.StandardButton.Cancel,
            )
            if reply != QMessageBox.StandardButton.Yes:
                return
        item.delete()
        self.library_changed.emit()

    def _delete_franchise_members(self, members) -> None:
        members = list(members or [])
        if not members:
            return
        names = "\n".join(f"• {getattr(m, 'title', 'Untitled')}" for m in members[:20])
        if len(members) > 20:
            names += f"\n… and {len(members) - 20} more"
        confirm = self._settings.value("library/confirm_delete", True, type=bool)
        if confirm:
            reply = QMessageBox.question(
                self,
                "Delete franchise seasons",
                f"Delete all {len(members)} seasons in this franchise?\n\n{names}\n\n"
                "This removes each season row from your library.",
                QMessageBox.StandardButton.Cancel | QMessageBox.StandardButton.Yes,
                QMessageBox.StandardButton.Cancel,
            )
            if reply != QMessageBox.StandardButton.Yes:
                return
        for member in members:
            member.delete()
        self.library_changed.emit()

    def _on_delete_selected(self) -> None:
        from animevault.ui.franchise_card import FranchiseCard

        selected = (
            self._web_selected
            if self._web_view is not None
            else [c for c in self._grid.cards if c.is_selected()]
        )
        if not selected:
            return
        selected_items = []
        for item in selected:
            if isinstance(item, FranchiseCard):
                selected_items.extend(item.member_records)
            else:
                selected_items.append(
                    item if self._web_view is not None else item.item
                )
        names = "\n".join(f"• {item.title}" for item in selected_items[:10])
        if len(selected_items) > 10:
            names += f"\n… and {len(selected_items) - 10} more"
        confirm = self._settings.value("library/confirm_delete", True, type=bool)
        if confirm:
            reply = QMessageBox.question(
                self,
                "Delete",
                f"Delete {len(selected_items)} item(s)?\n\n{names}\n\n"
                "This will remove them from your library.",
                QMessageBox.StandardButton.Cancel | QMessageBox.StandardButton.Yes,
                QMessageBox.StandardButton.Cancel,
            )
            if reply != QMessageBox.StandardButton.Yes:
                return
        for item in selected_items:
            item.delete()
        self._on_select_toggled(False)
        self.library_changed.emit()

    def _toggle_card_selection(self, card) -> None:
        if not self._select_mode:
            return
        card.set_selected(not card.is_selected())
        self._delete_button.setEnabled(
            any(c.is_selected() for c in self._grid.cards)
        )

    def _toggle_selection_mode(self) -> None:
        self._on_select_toggled(not self._select_mode)

    def _on_import_xlsx(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Import Excel", "", "Excel Files (*.xlsx)"
        )
        if path:
            self._run_xlsx_import(path)

    def _on_import_sql(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Import SQL Dump", "", "SQL Files (*.sql);;All Files (*)"
        )
        if path:
            self._run_sql_import(path)

    def _on_import_csv(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Import CSV",
            "",
            "CSV Files (*.csv *.txt);;All Files (*)",
        )
        if path:
            self._run_csv_import(path)

    # ── Export ─────────────────────────────────────────────────────

    def _on_export(self, fmt: str) -> None:
        """Export the library to CSV, XLSX, ODS or a SQL dump."""
        from animevault.services.importers.exporter import export_library

        filters = {
            "csv": "CSV Files (*.csv)",
            "xlsx": "Excel Files (*.xlsx)",
            "ods": "OpenDocument Files (*.ods)",
            "sql": "SQL Files (*.sql)",
        }
        default_ext = {"csv": "csv", "xlsx": "xlsx", "ods": "ods", "sql": "sql"}[fmt]
        suggested = str(Path.home() / f"animevault-export.{default_ext}")

        path, _ = QFileDialog.getSaveFileName(
            self,
            f"Export to {fmt.upper()}",
            suggested,
            filters.get(fmt, "All Files (*)"),
        )
        if not path:
            return

        # Ensure the extension matches the chosen format.
        if not path.lower().endswith(f".{default_ext}"):
            path = f"{path}.{default_ext}"

        try:
            result = export_library(path, fmt=fmt)
        except Exception as exc:
            QMessageBox.critical(self, "Export failed", str(exc))
            return

        QMessageBox.information(
            self,
            "Export complete",
            f"Exported {result.row_count} record(s) to:\n{result.path}",
        )

    def _run_csv_import(self, path: str) -> None:
        from animevault.ui.import_dialogs import run_csv_import_flow

        run_csv_import_flow(self, path, on_done=self.library_changed.emit)

    def _run_xlsx_import(self, path: str) -> None:
        from animevault.ui.import_dialogs import run_xlsx_import_flow

        run_xlsx_import_flow(self, path, on_done=self.library_changed.emit)

    def _run_sql_import(self, path: str) -> None:
        from animevault.ui.import_dialogs import run_sql_import_flow

        run_sql_import_flow(self, path, on_done=self.library_changed.emit)

    def _on_cloud_sync(self) -> None:
        """Open the optional Google account / cloud sync dialog."""
        from animevault.ui.account_dialog import AccountDialog

        dialog = AccountDialog(self)
        self._apply_native_localization(dialog)
        dialog.exec()

    def _on_backup(self) -> None:
        from animevault.migration import backup_database

        path = backup_database()
        if path is None:
            QMessageBox.information(self, "Backup", "No database file to back up yet.")
        else:
            QMessageBox.information(self, "Backup", f"Database backed up to:\n{path}")

    # ── Bulk enrichment ────────────────────────────────────────────

    def _on_bulk_enrich(self, refresh_all: bool, items: list | None = None) -> None:
        from animevault.services.workers import BulkEnrichmentWorker

        if items is None:
            animes = Anime.all()
            literature = Literature.all()
            items = animes + literature
        if not items:
            QMessageBox.information(self, "Empty Library", "There is nothing to enrich.")
            return

        title_mode = "Refreshing All Data" if refresh_all else "Fetching Missing Data"
        self._progress_dialog = QProgressDialog(
            "Initializing fetcher...", "Cancel", 0, len(items), self
        )
        self._progress_dialog.setWindowTitle(title_mode)
        self._progress_dialog.setWindowModality(Qt.WindowModality.WindowModal)
        self._progress_dialog.setMinimumDuration(200)
        from animevault.ui.liquid_dialog_styles import style_bulk_progress_dialog
        style_bulk_progress_dialog(self._progress_dialog)

        from animevault.services.import_tree import ImportTree

        checkpoint = ImportTree.JOBS_DIR / "latest.json"
        self._bulk_worker = BulkEnrichmentWorker(
            items,
            refresh_all=refresh_all,
            parent=self,
            checkpoint_path=checkpoint,
            resume_from=checkpoint if not refresh_all else None,
        )
        self._bulk_worker.finished.connect(self._on_bulk_worker_stopped)
        self._progress_dialog.canceled.connect(self._bulk_worker.cancel)
        self._bulk_worker.progress.connect(self._on_bulk_progress)
        self._bulk_worker.enrichment_finished.connect(self._on_bulk_finished)
        self._bulk_worker.poster_ready.connect(self._on_poster_ready)
        self._bulk_worker.start()

    def _on_bulk_worker_stopped(self) -> None:
        """Join and release the worker, then resume a deferred close."""
        worker = self._bulk_worker

        if worker is not None:
            worker.wait()
            worker.deleteLater()
            self._bulk_worker = None

        if self._progress_dialog is not None:
            self._progress_dialog.close()
            self._progress_dialog = None

        if self._shutdown_requested:
            QTimer.singleShot(0, self.close)

    def _on_bulk_progress(self, current, total, message, stats) -> None:
        if self._progress_dialog:
            self._progress_dialog.setValue(current)
            self._progress_dialog.setLabelText(
                f"{message}\n\nProgress: {current} / {total}\n"
                f"Updated: {stats.get('updated', 0)} | "
                f"Metadata: {stats.get('metadata_completed', 0)} | "
                f"Posters: {stats.get('poster_completed', 0)} "
                f"(failed {stats.get('poster_failed', 0)}) | "
                f"Cache hits: {stats.get('cached', 0)} | "
                f"Already complete: {stats.get('skipped_complete', 0)} | "
                f"Metadata failed: {stats.get('failed', 0)} | "
                f"No match: {stats.get('not_found', 0)}"
            )

    def _on_poster_ready(self, item_id: int, path: str) -> None:
        """Update visible cards when the existing poster worker completes."""
        if self._web_view is not None:
            self._web_view.bridge.update_poster(item_id, path)
            return
        for card in self._grid.cards:
            item = getattr(card, "item", None)
            if getattr(item, "id", None) != item_id:
                continue
            if isinstance(item, Literature):
                item.cover_path = path
            else:
                item.poster_path = path
            card.refresh_art(path)

    def _on_bulk_finished(self, stats) -> None:
        self._last_enrichment_stats = dict(stats)

        if self._shutdown_requested:
            logger.info(
                "Enrichment finished during shutdown; "
                "suppressing refresh and summary."
            )
            return

        if self._progress_dialog is not None:
            self._progress_dialog.close()
            self._progress_dialog = None

        self.library_changed.emit()
        failure_details = list(stats.get("failure_details", []))
        failed_ids = {
            row.get("item_id") for row in failure_details if row.get("item_id") is not None
        }
        all_items = Anime.all() + Literature.all()
        self._failed_items = [item for item in all_items if getattr(item, "id", None) in failed_ids]
        self._retry_failed_button.setEnabled(bool(self._failed_items))
        if self._shared_bridge is not None:
            self._shared_bridge.retryAvailableChanged.emit(bool(self._failed_items))

        summary = (
            f"Total records: {stats.get('total', 0)}  |  Unique titles: {stats.get('unique_titles', 0)}  |  Tasks: {stats.get('total_tasks', 0)}\n"
            f"Metadata updated: {stats.get('updated', 0)}  |  Cache hits: {stats.get('cached', 0)}\n"
            f"Already complete/skipped: {stats.get('skipped_complete', 0)}\n"
            f"Posters downloaded: {stats.get('poster_completed', 0)}  |  Poster failures: {stats.get('poster_failed', 0)}\n"
            f"Metadata failures: {stats.get('failed', 0)}  |  No reliable title match: {stats.get('not_found', 0)}  |  Permanently unresolved: {stats.get('permanently_unresolved', 0)}\n"
            f"Discovery: {stats.get('no_candidate_found', 0)} no candidates, {stats.get('low_confidence_candidates', 0)} low confidence, {stats.get('ambiguous_candidates', 0)} ambiguous, {stats.get('provider_unavailable', 0)} unavailable, {stats.get('provider_rate_limited', 0)} rate limited\n"
            f"Retries: {stats.get('retry_attempts', 0)}  |  Cancelled: {stats.get('cancelled', 0)}"
        )
        dialog = QMessageBox(self)
        dialog.setWindowTitle("Enrichment Summary")
        dialog.setText(summary)
        dialog.addButton("Close", QMessageBox.ButtonRole.RejectRole)
        export_button = None
        retry_button = None
        if failure_details:
            export_button = dialog.addButton("Export Failure Report…", QMessageBox.ButtonRole.ActionRole)
        if self._failed_items:
            retry_button = dialog.addButton("Retry Failed", QMessageBox.ButtonRole.ActionRole)
        dialog.exec()
        clicked = dialog.clickedButton()
        if clicked is export_button and export_button is not None:
            self._export_enrichment_report()
        elif clicked is retry_button and retry_button is not None:
            self._retry_failed_enrichment()

    def _retry_failed_enrichment(self) -> None:
        if not self._failed_items or self._bulk_worker is not None and self._bulk_worker.isRunning():
            return
        retry_items = list(self._failed_items)
        self._failed_items = []
        self._retry_failed_button.setEnabled(False)
        if self._shared_bridge is not None:
            self._shared_bridge.retryAvailableChanged.emit(False)
        self._on_bulk_enrich(False, items=retry_items)

    def _export_enrichment_report(self) -> None:
        import csv
        import json

        rows = list(self._last_enrichment_stats.get("failure_details", []))
        if not rows:
            QMessageBox.information(self, "Failure Report", "There are no failed tasks to export.")
            return
        path, selected = QFileDialog.getSaveFileName(
            self,
            "Export Enrichment Failure Report",
            "enrichment-failures.json",
            "JSON (*.json);;CSV (*.csv)",
        )
        if not path:
            return
        target = Path(path)
        if not target.suffix:
            target = target.with_suffix(".csv" if "CSV" in selected else ".json")
        try:
            if target.suffix.lower() == ".csv":
                columns = list(rows[0])
                with target.open("w", newline="", encoding="utf-8-sig") as handle:
                    writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
                    writer.writeheader()
                    writer.writerows(rows)
            else:
                target.write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")
        except OSError as exc:
            QMessageBox.warning(self, "Failure Report", f"Could not write the report:\n{exc}")
        else:
            QMessageBox.information(self, "Failure Report", f"Report saved to:\n{target}")


    # ── Menus / dialogs ────────────────────────────────────────────

    def _show_about(self) -> None:
        """Show the established About dialog with version and build details."""
        from animevault import __version__

        QMessageBox.about(
            self,
            "About AnimeVault",
            f"<b>AnimeVault</b> v{__version__}<br>"
            "Anime, Manga, Manhwa and Manhua library manager with "
            "multi-provider metadata enrichment.<br><br>"
            "Built with PySide6 and SQLite.",
        )

    def _show_readme(self) -> None:
        """Open the canonical AniListVault README on GitHub."""
        self._open_external_url(
            "https://github.com/rudy0senpai/AniListVault/blob/main/README.md",
            "Documentation",
        )

    def _show_developer_profile(self) -> None:
        """Open the developer's public GitHub profile."""
        self._open_external_url(
            "https://github.com/rudy0senpai",
            "Developer Profile",
        )

    def _open_external_url(self, url: str, description: str) -> None:
        """Open a trusted project URL using the system default browser."""
        if not QDesktopServices.openUrl(QUrl(url)):
            QMessageBox.warning(
                self,
                description,
                f"Could not open the following address:\\n{url}",
            )


# (theme-change callbacks were retired with the 26-theme system)

    def _on_effects_changed(self, reduced: bool) -> None:
        from animevault.ui.theme import liquid_glass, set_reduce_effects

        set_reduce_effects(reduced)
        for scroll_area in self.findChildren(ScrollRevealArea):
            scroll_area.set_effects_reduced(reduced)
        for card in self.findChildren(MediaCard):
            card.set_effects_reduced(reduced)
        self._set_liquid_glass(liquid_glass())

    def _set_liquid_glass(self, enabled: bool) -> None:
        if enabled:
            self.centralWidget().setProperty("class", "liquid-glass-enabled")
        else:
            self.centralWidget().setProperty("class", "")
        self.centralWidget().style().unpolish(self.centralWidget())
        self.centralWidget().style().polish(self.centralWidget())

    def _on_liquid_glass_changed(self, enabled: bool) -> None:
        self._set_liquid_glass(enabled)

    def _show_dashboard(self) -> None:
        """Open the React dashboard rendered from the Python model bridge."""
        if self._web_view is None:
            QMessageBox.warning(self, "Dashboard", "The React dashboard requires the embedded WebEngine library surface.")
            return
        try:
            self._stack.setCurrentIndex(0)
            self._web_view.page().runJavaScript("window.dispatchEvent(new Event('animevault:dashboard'))")
        except Exception as e:
            logger.exception("Failed to show dashboard: %s", e)
            QMessageBox.critical(self, "Dashboard Error", f"Failed to show dashboard: {e}")

    def _show_library(self) -> None:
        """Return to the React library and refresh its current query."""
        try:
            self._stack.setCurrentIndex(0)
            if self._web_view is not None:
                self._web_view.page().runJavaScript("window.dispatchEvent(new Event('animevault:library'))")
            self.refresh()
        except Exception as e:
            logger.exception("Failed to show library: %s", e)

    def _clear_dashboard_query(self) -> None:
        self._dashboard_filters = None
        self._dashboard_ranking = "title_asc"

    def _apply_dashboard_filters(self, filters: dict, ranking: str) -> None:
        """Apply a dashboard query to the same cached records used by the library."""
        from animevault.ui.dashboard_stats import normalize_dashboard_filters

        self._clear_dashboard_query()
        self._search_mode = "standard"
        self._natural_search_plan = None
        self._natural_search_results = None
        self._search_text = ""
        self._search_field.blockSignals(True)
        self._search_field.clear()
        self._search_field.blockSignals(False)

        self._filter_status = "All"
        self._filter_tier = "all"
        self._filter_type = "All"
        for combo in (self._filter_combo, self._status_combo, self._type_combo):
            combo.blockSignals(True)
            combo.setCurrentText("All")
            combo.blockSignals(False)

        filters = normalize_dashboard_filters(filters)
        self._dashboard_filters = filters
        self._dashboard_ranking = ranking
        sort_modes = {
            "title_asc": "title",
            "title_desc": "title_desc",
            "highest_score": "score_desc",
            "lowest_score": "score_asc",
            "most_progress": "progress",
            "least_progress": "progress_asc",
            "recent_activity": "recent_activity",
        }
        self._sort_mode = sort_modes[ranking]
        for index in range(self._sort_combo.count()):
            if self._sort_combo.itemData(index) == self._sort_mode:
                self._sort_combo.setCurrentIndex(index)
                break

        selected_media = filters.get("media")
        if selected_media in {MEDIA_ANIME, MEDIA_MANGA, MEDIA_MANHWA, MEDIA_MANHUA}:
            self._category = selected_media
            for category, button in self._nav_buttons.items():
                button.setChecked(category == selected_media)
            self._search_field.setPlaceholderText(
                f"Search {CATEGORY_LABELS[selected_media]}..."
            )
            self._add_button.setText(f"＋  Add {CATEGORY_LABELS[selected_media]}")
            self._topbar.set_category(selected_media)
            self._populate_type_filter()

        self._show_library()

    def _refresh_dashboard(self) -> None:
        """Request fresh data through the React/Python dashboard bridge."""
        if self._web_view is not None:
            self._web_view.bridge.dashboardChanged.emit()

    def _on_settings_changed(self, settings_json: str) -> None:
        """Handle settings change from the React settings UI."""
        try:
            settings = json.loads(settings_json)
            self._settings_panel.save_settings(settings)
        except (json.JSONDecodeError, ValueError) as exc:
            logger.warning("Invalid settings JSON: %s", exc)

    def _on_settings_applied(self, settings_json: str) -> None:
        """Handle settings apply from the React settings UI."""
        try:
            settings = json.loads(settings_json)
            self._settings_panel.save_settings(settings)
        except (json.JSONDecodeError, ValueError) as exc:
            logger.warning("Invalid settings JSON: %s", exc)

    def _on_settings_action(self, action_id: str) -> None:
        """Handle a settings action button click."""
        logger.info("Settings action from UI: %s", action_id)
        if action_id == "data.backupNow":
            self._on_backup()
        elif action_id == "data.clearCache":
            self._on_clear_cache()
        elif action_id == "about.update":
            self._on_check_for_updates()
        elif action_id == "about.licenses":
            self._on_view_licenses()

    def _show_settings_panel(self) -> None:
        """Open the LiquidGlass settings panel as a dialog."""
        from animevault.services.backup_service import backup_database
        from animevault.services.cache_service import CacheService
        from animevault.services.notification_service import NotificationService
        from animevault.services.update_service import UpdateService, view_licenses
        from animevault.ui.settings_service import SettingsService, Settings
        from animevault.ui.settings_panel import SettingsPanel

        panel = SettingsPanel(self)
        self._settings_panel = panel

        settings = Settings()
        self._settings_service = SettingsService()

        dialog = QDialog(self)
        dialog.setObjectName("settingsPanelDialog")
        dialog.setWindowTitle("Settings")
        dialog.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Dialog)
        dialog.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        dialog.setStyleSheet("QDialog#settingsPanelDialog { background: transparent; border: none; }")
        dialog.resize(1040, 740)

        # React web view for the standalone LiquidGlass settings panel
        from animevault.ui.web_view import AnimeWebView

        self._settings_view = AnimeWebView(dialog, bridge=panel.bridge, surface="settings")
        self._settings_view.setObjectName("settingsGlassView")
        self._settings_view.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self._settings_view.setStyleSheet("background: transparent;")
        self._settings_view.page().setBackgroundColor(QColor(0, 0, 0, 0))
        panel.bridge.closeRequested.connect(dialog.reject)

        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self._settings_view)

        # Center over the main window so the translucent panel frames cleanly.
        frame = dialog.frameGeometry()
        frame.moveCenter(self.frameGeometry().center())
        dialog.move(frame.topLeft())

        # Keep the main Gacha/Classic WebView presenting smoothly while the modal opens.
        def _refresh_parent_surface() -> None:
            self.update()
            if self._web_view is not None:
                self._web_view.update()

        self._apply_native_localization(dialog)
        QTimer.singleShot(0, _refresh_parent_surface)
        dialog.exec()
        QTimer.singleShot(0, _refresh_parent_surface)

    def _on_clear_cache(self) -> None:
        """Handle cache clearing."""
        count = self._settings_panel.clear_cache()
        self.statusMessage(f"Cache cleared ({count} files removed)")
        self._show_status_notification(f"Cache cleared ({count} files removed)")

    def _on_check_for_updates(self) -> None:
        """Check for updates."""
        has_update, version = self._settings_panel.check_for_updates()
        if has_update:
            self.statusMessage(f"Update available: {version}")
            self._show_status_notification(f"Update available: {version}")
        else:
            self.statusMessage("You are on the latest version")
            self._show_status_notification("You are on the latest version")

    def _on_view_licenses(self) -> None:
        """Display open-source licenses."""
        self._settings_panel.view_licenses()
        self.statusMessage("Licenses dialog displayed")

    def _show_status_notification(self, message: str, level: str = "info") -> None:
        """Show a status message to the user."""
        if self.parent() is not None:
            self.parent().statusMessage(message, level)

    def statusMessage(self, message: str, level: str = "info") -> None:
        """Placeholder for status message display."""
        # In a real app, this would update a status bar widget
        logger.info("[%s] %s", level.upper(), message)

    def _show_recommendations(self) -> None:
        """Show one reusable, independent Recommendations window."""
        from animevault.services.feedback_store import default_state_dir
        from animevault.ui.recommendations_window import open_recommendations

        window = getattr(self, "_recommendation_window", None)
        if window is not None:
            try:
                apply_prefs = getattr(window, "apply_ui_preferences", None)
                if callable(apply_prefs):
                    apply_prefs(getattr(self, "_saved_settings", None))
                window.show()
                window.raise_()
                window.activateWindow()
                return
            except RuntimeError:
                self._recommendation_window = None

        def library_provider():
            return list(Anime.all()) + list(Literature.all())

        from animevault.app import get_app
        state_dir = getattr(get_app(), "state_dir", None) or default_state_dir()
        win = open_recommendations(self, library_provider, state_dir)
        self._recommendation_window = win
        self._apply_native_localization(win)
        win.addRequested.connect(self.add_planned_from_json, Qt.ConnectionType.UniqueConnection)
        win.destroyed.connect(lambda _=None: setattr(self, "_recommendation_window", None))

    def add_planned_from_json(self, payload_json: str) -> Optional[Anime]:
        """Insert a recommended anime into the library as Plan to Watch."""
        from animevault.models.anime import STATUS_PLAN_TO_WATCH

        try:
            data = json.loads(payload_json)
        except (TypeError, ValueError) as exc:
            self.statusMessage(f"Could not add recommendation: invalid payload ({exc})", "error")
            return None

        if not isinstance(data, dict):
            self.statusMessage("Could not add recommendation: invalid candidate data.", "error")
            return None

        title = str(data.get("title") or data.get("titleJp") or "").strip()
        if not title:
            self.statusMessage("Could not add recommendation: missing title.", "error")
            return None

        def _pos_int(val) -> Optional[int]:
            if val is None or val == "" or isinstance(val, bool):
                return None
            try:
                n = int(val)
                return n if n > 0 else None
            except (TypeError, ValueError):
                return None

        anilist_id = _pos_int(data.get("id") if data.get("id") is not None else data.get("anilist_id"))
        mal_id = _pos_int(data.get("malId") if data.get("malId") is not None else data.get("mal_id"))
        title_ja = str(data.get("titleJp") or data.get("title_ja") or "").strip()

        existing = None
        if anilist_id is not None:
            existing = Anime.find_by_provider_id(anilist_id=anilist_id)
        if existing is None and mal_id is not None:
            existing = Anime.find_by_provider_id(mal_id=mal_id)
        if existing is None:
            existing = Anime.find_by_title(title)
        if existing is None and title_ja:
            existing = Anime.find_by_title(title_ja)

        if existing is not None:
            self.statusMessage(f'"{existing.title}" is already in your library.', "info")
            return None

        raw_episodes = data.get("episodes")
        try:
            episodes = max(0, int(raw_episodes)) if raw_episodes is not None else 0
        except (TypeError, ValueError):
            episodes = 0

        raw_year = data.get("year")
        season_year = _pos_int(raw_year)

        genres = [str(g).strip() for g in (data.get("tags") or data.get("genres") or []) if str(g).strip()]
        studios = [str(s).strip() for s in (data.get("studios") or []) if str(s).strip()]

        created = Anime.create(
            title=title,
            title_ja=title_ja,
            episodes=episodes,
            status=STATUS_PLAN_TO_WATCH,
            synopsis=str(data.get("synopsis") or "").strip(),
            media_type=str(data.get("type") or "").strip(),
            airing_status=str(data.get("status") or "").strip(),
            genres=genres,
            studios=studios,
            season_year=season_year,
            poster_url=str(data.get("img") or data.get("poster_url") or "").strip(),
            anilist_id=anilist_id,
            mal_id=mal_id,
            source_provider="anilist" if anilist_id is not None else "",
        )
        self.library_changed.emit()
        self.statusMessage(f'Added "{created.title}" to Plan to Watch.', "info")
        return created

    # ── Settings application (Liquid Glass) ───────────────────────────────

    def set_appearance(
        self,
        *,
        theme_id: str,
        accent: str,
        secondary: str,
        bg: str,
        surface: str,
        text: str,
        glass: int,
        animations: bool,
        reduce: bool,
    ) -> None:
        """Apply appearance settings to the running application."""
        from animevault.ui.theme import application_stylesheet_for_preferences

        # Persist appearance preferences to QSettings.
        self._settings.setValue("appearance/reduce_effects", reduce)
        self._settings.setValue("appearance/liquid_glass", glass > 0 and not reduce)
        self._settings.setValue("appearance/theme_id", theme_id)
        self._settings.setValue("appearance/glass", glass)
        self._settings.sync()

        colors = {"accent": accent, "secondary": secondary, "bg": bg,
                  "surface": surface, "text": text}
        self._appearance_preferences = {
            "themeId": theme_id, "colors": colors, "glass": glass,
            "animations": animations, "reduce": reduce,
        }
        self.setStyleSheet(application_stylesheet_for_preferences(colors))

        # Propagate the new theme to custom-painted widgets so the
        # Bubble navigation header and Liquid Bubble top bar recolour
        # immediately without a restart.
        apply_theme(theme_id, {"accent": accent, "secondary": secondary,
                                "bg": bg, "surface": surface, "text": text,
                                "glass": f"255"})

        # Apply the palette to the Bubble navigation header so the custom
        # glass widgets recolour immediately without a restart.
        if self._header is not None:
            self._header.set_theme(colors, theme_id)
        # Update native widgets (scroll areas, cards) so the reduced-effects
        # preference is honoured across the desktop UI.
        for scroll in self.findChildren(QScrollArea):
            from animevault.ui.scroll_animation import ScrollRevealArea
            if isinstance(scroll, ScrollRevealArea):
                scroll.set_effects_reduced(reduce)
        for card in self.findChildren(MediaCard):
            card.set_effects_reduced(reduce)

        # Keep the desktop chrome and the main embedded surface in sync.
        self._set_liquid_glass(glass > 0 and not reduce)
        self._apply_settings_to_library_web()

    def set_application_experience(self, experience_id: str) -> None:
        """Switch the running application presentation independently of palette."""
        if experience_id not in {"classic", "gacha-vault"}:
            raise ValueError(f"Unsupported application experience: {experience_id!r}")
        self._experience_id = experience_id
        self._apply_experience_visibility()

    def _apply_library_view(self, mode: str, *, persist: bool = False, apply_web: bool = True) -> None:
        """Apply a library view to the native grid, topbar, and web surface."""
        mode = mode if mode in {"Grid", "List", "Compact"} else "Grid"
        preferences = getattr(self, "_library_preferences", None)
        if preferences is not None:
            preferences["view"] = mode
        if persist:
            self._settings.setValue("library/view", mode)
            self._settings.sync()
        if apply_web:
            web_view = getattr(self, "_web_view", None)
            surface = getattr(self, "_library_surface", None)
            if web_view is not None and surface is not None and surface.currentWidget() is web_view:
                self._apply_settings_to_library_web()
        grid = getattr(self, "_grid", None)
        if grid is not None and hasattr(grid, "set_view_mode"):
            grid.set_view_mode(mode)
        topbar = getattr(self, "_topbar", None)
        if topbar is not None and hasattr(topbar, "set_view_mode"):
            topbar.set_view_mode(mode, emit=False)

    def _apply_experience_visibility(self) -> None:
        """Hide classic native chrome only in Gacha mode."""
        gacha_active = (
            getattr(self, "_experience_id", "classic") == "gacha-vault"
            and getattr(self, "_web_view", None) is not None
        )
        selection_bar = getattr(self, "_native_selection_toolbar", None)
        for widget in getattr(self, "_experience_chrome_widgets", ()):
            if gacha_active:
                widget.setVisible(False)
            elif widget is selection_bar:
                widget.setVisible(bool(getattr(self, "_selection_mode", False)))
            else:
                widget.setVisible(True)

    def set_library_defaults(
        self,
        *,
        view: str,
        show_progress: bool,
        confirm_delete: bool,
        auto_complete: bool,
    ) -> None:
        """Apply library display preferences."""
        self._settings.setValue("library/view", view)
        self._settings.setValue("library/progress", show_progress)
        self._settings.setValue("library/confirm_delete", confirm_delete)
        self._settings.setValue("library/auto_complete", auto_complete)
        self._settings.sync()
        self._library_preferences = {
            "view": view,
            "progress": bool(show_progress),
            "confirmDelete": bool(confirm_delete),
            "autoComplete": bool(auto_complete),
        }
        self._apply_library_view(view, persist=False, apply_web=False)
        self._apply_settings_to_library_web()

    def _apply_settings_to_library_web(self, *_args) -> None:
        """Push committed appearance and library preferences into the React view."""
        from animevault.ui.library_settings_bridge import build_library_settings_script

        language = getattr(getattr(self, "_saved_settings", None), "language", {}).get("lang", "en")
        date_format = getattr(getattr(self, "_saved_settings", None), "language", {}).get("date", "DD/MM/YYYY")
        if self._shared_bridge is not None:
            self._shared_bridge.languageChanged.emit(language)
        if self._web_view is None:
            return
        script = build_library_settings_script(
            experience_id=getattr(self, "_experience_id", "classic"),
            appearance=self._appearance_preferences,
            library=self._library_preferences,
            card_effects=self._card_effects_preferences,
            language=language,
            date_format=date_format,
        )
        self._web_view.page().runJavaScript(script)

    def apply_additional_settings(self, settings: Settings) -> None:
        """Apply persisted preferences handled outside appearance/library UI."""
        self._saved_settings = settings
        self._experience_id = settings.experienceId
        self._apply_experience_visibility()
        rec_window = getattr(self, "_recommendation_window", None)
        if rec_window is not None:
            apply_prefs = getattr(rec_window, "apply_ui_preferences", None)
            if callable(apply_prefs):
                apply_prefs(settings)
        self._card_effects_preferences = {
            **Settings().cardEffects,
            **settings.cardEffects,
        }
        settings_sections = (
            "notifications",
            "data",
            "metadata",
            "recommendations",
            "performance",
            "language",
            "cardEffects",
        )
        for section in settings_sections:
            values = getattr(settings, section, {})
            for key, value in values.items():
                self._settings.setValue(f"preferences/{section}/{key}", value)
        self._settings.sync()

        reduced_card_effects = (
            settings.reduce or not settings.animations
        )
        for card in self.findChildren(MediaCard):
            card.set_effects_reduced(reduced_card_effects)
            card.set_holographic_enabled(
                self._card_effects_preferences.get("holographic", True)
            )

        notifications = settings.notifications
        self._notification_service.set_enabled(True)
        self._notification_service.set_episodes(bool(notifications.get("episodes", True)))
        self._notification_service.set_reminders(bool(notifications.get("reminders", False)))
        self._notification_service.set_badge_count(1 if notifications.get("badge", True) else 0)
        self._cache_service.set_max_size(int(settings.performance.get("cache", 500)))
        self._maybe_create_scheduled_backup()
        self._apply_native_localization()
        self._apply_settings_to_library_web()

    def _apply_native_localization(self, root: QWidget | None = None) -> None:
        """Translate native static labels while leaving record/user text unchanged."""
        language = getattr(getattr(self, "_saved_settings", None), "language", {}).get("lang", "en")
        catalog = LocalizationService.get_catalog(language)
        root = root or self
        widgets = [root, *root.findChildren(QWidget)]
        direction = Qt.LayoutDirection.RightToLeft if LocalizationService.is_rtl(language) else Qt.LayoutDirection.LeftToRight
        application = QApplication.instance()
        if application is not None:
            application.setLayoutDirection(direction)
        for widget in widgets:
            widget.setLayoutDirection(direction)

        def translate_property(obj, name: str, getter, setter) -> None:
            original = obj.property(name)
            current = getter()
            if original is None:
                if current not in catalog:
                    return
                original = current
                obj.setProperty(name, original)
            translated = catalog.get(str(original), str(original))
            if current != translated:
                setter(translated)

        for widget in widgets:
            if isinstance(widget, (QLabel, QAbstractButton)) and not widget.property("_av_user_text"):
                translate_property(widget, "_av_i18n_text", widget.text, widget.setText)
            if isinstance(widget, QLineEdit):
                translate_property(
                    widget,
                    "_av_i18n_placeholder",
                    widget.placeholderText,
                    widget.setPlaceholderText,
                )
            if widget.isWindow():
                translate_property(widget, "_av_i18n_window_title", widget.windowTitle, widget.setWindowTitle)
            translate_property(widget, "_av_i18n_tooltip", widget.toolTip, widget.setToolTip)
            if isinstance(widget, QComboBox):
                # Filter vocabularies are owned by the top bar and must not be
                # overwritten by the static localization catalog.
                if widget.objectName() == "BubbleCombo":
                    continue
                original_items = widget.property("_av_i18n_items")
                if original_items is None:
                    original_items = [widget.itemText(index) for index in range(widget.count())]
                    widget.setProperty("_av_i18n_items", original_items)
                for index, original in enumerate(original_items):
                    translated = catalog.get(str(original), str(original))
                    if widget.itemText(index) != translated:
                        widget.setItemText(index, translated)

        for action in root.findChildren(QAction):
            translate_property(action, "_av_i18n_text", action.text, action.setText)
            translate_property(action, "_av_i18n_tooltip", action.toolTip, action.setToolTip)

    def _maybe_create_scheduled_backup(self) -> None:
        """Create one safe backup per selected interval and enforce retention."""
        if not getattr(self, "_saved_settings", None):
            return
        config = self._saved_settings.data
        if not config.get("autoBackup", True):
            return
        now = datetime.now()
        raw_last = self._settings.value("data/last_auto_backup", "", type=str)
        try:
            last = datetime.fromisoformat(raw_last) if raw_last else None
        except ValueError:
            last = None
        interval_days = {"Daily": 1, "Weekly": 7, "Monthly": 30}.get(config.get("every", "Weekly"), 7)
        if last is not None and now - last < timedelta(days=interval_days):
            return
        path = backup_database()
        if path is None:
            return
        self._settings.setValue("data/last_auto_backup", now.isoformat(timespec="seconds"))
        self._settings.sync()
        purge_old_backups(max(1, int(config.get("keep", 7))))

    def set_settings_view_visible(self, visible: bool) -> None:
        """Show or hide the settings web view."""
        if self._settings_view is not None:
            self._settings_view.setVisible(visible)

    def _refresh_recommendations(self) -> None:
        # Re-run recommendation loading.  The panel refreshes itself via
        # its refresh_requested signal; nothing else needed here.
        pass

    def _quit(self) -> None:
        from PySide6.QtWidgets import QApplication

        app = QApplication.instance()
        if app is not None:
            app.quit()