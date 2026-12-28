"""Qt WebEngine host and narrow Python-to-React library bridge."""
from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any, Iterable

from PySide6.QtCore import QObject, QUrl, QUrlQuery, QTimer, Signal, Slot
from PySide6.QtGui import QAction, QCursor, QColor
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtWebEngineCore import QWebEngineSettings
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QMenu, QMessageBox

from animevault.ui.frontend_diagnostics import (
    frontend_build_info,
    write_frontend_diagnostic,
)

logger = logging.getLogger(__name__)


def dashboard_records(records: Iterable[Any] | None = None) -> list[dict[str, Any]]:
    """Map persisted models or the current library cache into dashboard rows."""
    from animevault.models.anime import Anime
    from animevault.models.literature import Literature

    if records is None:
        rows = [*Anime.all(), *Literature.all()]
    else:
        rows = list(records)

    dashboard_rows = []
    for item in rows:
        if isinstance(item, Literature) or hasattr(item, "category"):
            category = str(_value(item, "category", "") or "").casefold()
            media_type = category if category in {"manga", "manhwa", "manhua"} else "unknown"
            started_at = str(_value(item, "started_at", "") or "")
            ended_at = str(_value(item, "ended_at", "") or "")
            dashboard_rows.append({
                "id": f"{media_type}:{_value(item, 'id', '')}",
                "title": _value(item, "title", ""),
                "media_type": media_type,
                "format": _value(item, "format", ""),
                "status": _value(item, "status", ""),
                "tier": _value(item, "tier"),
                "favorite": _value(item, "favorite", False),
                "progress": _value(item, "chapters_read", 0),
                "total": _value(item, "chapters", 0),
                "genres": _value(item, "genres", []) or [],
                "authors": _value(item, "authors", []) or [],
                "artists": _value(item, "artists", []) or [],
                "year": int(started_at[:4]) if started_at[:4].isdigit() else None,
                "score": None,
                "first_date": _value(item, "first_read"),
                "last_date": _value(item, "last_read"),
                "completed_date": _value(item, "completed_date"),
                "poster_present": bool(_value(item, "cover_url") or _value(item, "cover_path")),
                "description_present": bool(str(_value(item, "synopsis", "") or "").strip()),
                "release_date": bool(started_at or ended_at),
                "duration": 0,
                "season": None,
                "season_year": None,
                "airing_status": _value(item, "pub_status", ""),
                "source_provider": _value(item, "source_provider", ""),
                "mal_id": _value(item, "mal_id"),
                "anilist_id": _value(item, "anilist_id"),
                "kitsu_id": _value(item, "kitsu_id"),
                "rewatches": _value(item, "rewatches", 0),
                "origin": _value(item, "origin_country", ""),
                "serialization": _value(item, "serialization", ""),
                "pub_status": _value(item, "pub_status", ""),
                "volumes_read": _value(item, "volumes_read", 0),
            })
            continue

        aired_from = str(_value(item, "aired_from", "") or "")
        year = _value(item, "season_year") or (int(aired_from[:4]) if aired_from[:4].isdigit() else None)
        dashboard_rows.append({
            "id": f"anime:{_value(item, 'id', '')}",
            "title": _value(item, "title", ""),
            "media_type": "anime",
            "format": _value(item, "media_type", ""),
            "status": _value(item, "status", ""),
            "tier": _value(item, "tier"),
            "favorite": _value(item, "favorite", False),
            "progress": _value(item, "episodes_watched", 0),
            "total": _value(item, "episodes", 0),
            "genres": _value(item, "genres", []) or [],
            "studios": _value(item, "studios", []) or [],
            "year": year,
            "score": _value(item, "score"),
            "first_date": _value(item, "first_watched"),
            "last_date": _value(item, "last_watched"),
            "completed_date": _value(item, "completed_date"),
            "poster_present": bool(_value(item, "poster_url") or _value(item, "poster_path")),
            "description_present": bool(str(_value(item, "synopsis", "") or "").strip()),
            "release_date": bool(aired_from or _value(item, "aired_to")),
            "duration": _value(item, "duration", 0),
            "season": _value(item, "season", ""),
            "season_year": _value(item, "season_year"),
            "airing_status": _value(item, "airing_status", ""),
            "source_provider": _value(item, "source_provider", ""),
            "mal_id": _value(item, "mal_id"),
            "anilist_id": _value(item, "anilist_id"),
            "kitsu_id": _value(item, "kitsu_id"),
            "rewatches": _value(item, "rewatches", 0),
            "origin": None,
            "serialization": None,
            "pub_status": _value(item, "airing_status", ""),
            "volumes_read": 0,
        })
    return dashboard_rows


def _value(record: Any, name: str, default: Any = None) -> Any:
    value = getattr(record, name, default)
    return value if value is not None else default


def _local_cover(path: Any) -> str | None:
    if not path:
        return None
    candidate = Path(str(path)).expanduser()
    if not candidate.is_file():
        return None
    return QUrl.fromLocalFile(str(candidate.resolve())).toString()


def to_card(record: Any) -> dict[str, Any]:
    """Map one existing Anime/Literature model to the stable UI data contract."""
    category = str(_value(record, "category", "") or "").casefold()
    is_literature = category in {"manga", "manhwa", "manhua"}
    media_type = category if is_literature else "anime"
    if is_literature:
        total = _value(record, "chapters", 0) or None
        progress = _value(record, "chapters_read", 0) or 0
        unit = "chapters"
        volume_count = _value(record, "volumes", 0) or None
        kind = _value(record, "format", "") or category.capitalize()
        native_title = _value(record, "title_native", "")
        genres = _value(record, "genres", []) or []
        contributors = _value(record, "authors", []) or []
        serialization = _value(record, "serialization", "")
        aired = " → ".join(filter(None, [str(_value(record, "started_at", "") or ""), str(_value(record, "ended_at", "") or "")]))
        fetched = _value(record, "metadata_fetched_at", "")
        source = _value(record, "source_provider", "")
        anilist = _value(record, "anilist_id")
        mal = _value(record, "mal_id")
        duration = None
        season = None
        year = None
        native_title = native_title or _value(record, "title_en", "")
        rereads = _value(record, "rewatches", 0) or 0
    else:
        total = _value(record, "episodes", 0) or None
        progress = _value(record, "episodes_watched", 0) or 0
        unit = "episodes"
        volume_count = None
        kind = _value(record, "media_type", "") or "Anime"
        native_title = _value(record, "title_ja", "") or _value(record, "title_en", "")
        genres = _value(record, "genres", []) or []
        contributors = _value(record, "studios", []) or []
        serialization = ""
        aired = " → ".join(filter(None, [str(_value(record, "aired_from", "") or ""), str(_value(record, "aired_to", "") or "")]))
        fetched = _value(record, "metadata_fetched_at", "")
        source = _value(record, "source_provider", "")
        anilist = _value(record, "anilist_id")
        mal = _value(record, "mal_id")
        duration = _value(record, "duration") or None
        season = _value(record, "season") or None
        year = _value(record, "season_year")
        rereads = None
    key = f"{media_type}:{_value(record, 'id', '')}"
    data = {
        "id": key,
        "recordId": _value(record, "id"),
        "mediaType": media_type,
        "title": str(_value(record, "title", "") or ""),
        "nativeTitle": native_title or None,
        "cover": _local_cover(_value(record, "cover_path" if is_literature else "poster_path", "") or ""),
        "type": str(kind or ""),
        "total": total,
        "progress": progress,
        "unit": unit,
        "volumes": volume_count,
        "status": _status_label(record, is_literature),
        "tier": _value(record, "tier"),
        "favorite": bool(_value(record, "favorite", False)),
        "rewatches": rereads,
        "duration": duration,
        "season": season,
        "year": year,
        "aired": aired or None,
        "genres": list(genres),
        "studios": list(contributors) if not is_literature else None,
        "authors": list(contributors) if is_literature else None,
        "serialization": serialization or None,
        "synopsis": _value(record, "synopsis", "") or None,
        "anilistId": anilist,
        "malId": mal,
        "source": source or None,
        "fetchedAt": fetched or None,
    }
    return {key: value for key, value in data.items() if value is not None}


def _status_label(record: Any, is_literature: bool) -> str:
    if is_literature and callable(getattr(record, "status_label", None)):
        return str(record.status_label())
    return str(_value(record, "status", "") or "").replace("_", " ").title()


class LibraryBridge(QObject):
    """Fast cached reads plus UI actions routed back to MainWindow."""
    libraryChanged = Signal(str)
    tierEvolutionRequested = Signal(str)
    detailRequested = Signal(str)
    dashboardChanged = Signal()
    languageChanged = Signal(str)
    selectionChanged = Signal(int)
    selectionModeChanged = Signal(bool)
    categoryChanged = Signal(str)
    retryAvailableChanged = Signal(bool)

    # Canonical action registry: every valid menu action identifier.
    CANONICAL_ACTIONS = frozenset({
        "add_media",
        "dashboard",
        "recommendations",
        "settings",
        "settings_panel",
        "import_xlsx",
        "import_csv",
        "import_sql",
        "export_csv",
        "export_xlsx",
        "export_ods",
        "export_sql",
        "backup",
        "fetch_missing",
        "refresh_all",
        "cloud_sync",
        "about",
        "open_readme",
        "delete_selected",
        "bulk_edit",
        "retry_failed",
        "toggle_selection_mode",
    })

    # Canonical menu actions and their MainWindow handler. Values are method
    # names resolved with getattr at dispatch time, so a missing/renamed owner
    # method cannot break dispatch or construction. Export and bulk actions
    # carry their fixed arguments.
    MENU_ACTION_SPECS = {
        "add_media": ("_on_add", ()),
        "dashboard": ("_show_dashboard", ()),
        "recommendations": ("_show_recommendations", ()),
        "settings": ("_show_settings_panel", ()),
        "settings_panel": ("_show_settings_panel", ()),
        "import_xlsx": ("_on_import_xlsx", ()),
        "import_csv": ("_on_import_csv", ()),
        "import_sql": ("_on_import_sql", ()),
        "export_csv": ("_on_export", ("csv",)),
        "export_xlsx": ("_on_export", ("xlsx",)),
        "export_ods": ("_on_export", ("ods",)),
        "export_sql": ("_on_export", ("sql",)),
        "backup": ("_on_backup", ()),
        "fetch_missing": ("_on_bulk_enrich", (False,)),
        "refresh_all": ("_on_bulk_enrich", (True,)),
        "cloud_sync": ("_on_cloud_sync", ()),
        "about": ("_show_about", ()),
        "open_readme": ("_show_readme", ()),
        "delete_selected": ("_on_delete_selected", ()),
        "bulk_edit": ("_on_bulk_edit_selected", ()),
        "retry_failed": ("_retry_failed_enrichment", ()),
        "toggle_selection_mode": ("_toggle_selection_mode", ()),
    }

    # Actions that open modal UI and must be deferred off the WebChannel
    # callback, matching the previous deferral behavior (the static
    # dispatcher deferred add_media, settings and settings_panel only).
    DEFERRED_MENU_ACTIONS = frozenset({
        "add_media",
        "settings",
        "settings_panel",
    })

    def __init__(self, owner: Any) -> None:
        super().__init__(owner)
        self._owner = owner
        self._records: dict[str, Any] = {}
        self._cards: list[dict[str, Any]] = []
        self._card_index: dict[str, int] = {}
        self._library_json: str | None = "[]"
        self._selected: set[str] = set()
        self._selection_mode = False
        self._card_menu: QMenu | None = None
        self._card_menu_record: Any = None
        self._dashboard_revision = 0
        self._dashboard_source_id: int | None = None
        self._dashboard_cache: dict[tuple[int, str], str] = {}

    def replace_library(self, records: list[Any]) -> None:
        """Synchronize the visible library, using targeted updates when possible."""
        previous_cards = {card["id"]: card for card in self._cards}
        previous_order = [card["id"] for card in self._cards]

        new_records: dict[str, Any] = {}
        cards: list[dict[str, Any]] = []
        for record in records:
            card = to_card(record)
            cards.append(card)
            new_records[card["id"]] = record

        new_order = [card["id"] for card in cards]

        self._records = new_records
        self._cards = cards
        self._card_index = {card["id"]: idx for idx, card in enumerate(cards)}
        self._selected.intersection_update(self._records)
        self._library_json = None
        self._owner._on_web_selection_changed(self.selected_records())
        self.selectionChanged.emit(len(self._selected))

        if previous_order != new_order:
            # Membership or sort order changed. Keep Python's current
            # category, filtering and sorting authoritative.
            self.libraryChanged.emit(json.dumps(
                {"type": "reset", "items": self._cards},
                ensure_ascii=False,
            ))
        else:
            # IDs and ordering are stable. Keep React nodes in place and send
            # a single payload for multi-record updates.
            changed = [
                card for card in cards
                if previous_cards.get(card["id"]) != card
            ]
            if len(changed) == 1:
                self.libraryChanged.emit(json.dumps(
                    {"type": "upsert", "item": changed[0]},
                    ensure_ascii=False,
                ))
            elif changed:
                self.libraryChanged.emit(json.dumps(
                    {"type": "upsert_many", "items": changed},
                    ensure_ascii=False,
                ))

        self._dashboard_revision += 1
        self._dashboard_cache.clear()
        self.dashboardChanged.emit()

    def update_record(self, record: Any) -> None:
        """Update one cached record in O(1) when its key is unchanged; rekey otherwise."""
        new_card = to_card(record)
        new_id = new_card["id"]
        idx = self._card_index.get(new_id)
        if idx is not None and type(self._records.get(new_id)) is type(record):
            previous_card = self._cards[idx]
            self._records[new_id] = record
            self._cards[idx] = new_card
            self._library_json = None
            self._dashboard_revision += 1
            self._dashboard_cache.clear()
            if previous_card != new_card:
                self.libraryChanged.emit(json.dumps(
                    {"type": "upsert", "item": new_card},
                    ensure_ascii=False,
                ))
            self.dashboardChanged.emit()
            return

        # Key changed (e.g., category changed) or brand-new record: full resync
        # guarantees no stale category keys remain in the frontend.
        records = list(self._records.values())
        record_id = _value(record, "id")
        matched = False
        for index, current in enumerate(records):
            same_record = current is record
            same_database_row = (
                record_id is not None
                and type(current) is type(record)
                and _value(current, "id") == record_id
            )
            if same_record or same_database_row:
                records[index] = record
                matched = True
                break
        if not matched:
            records.append(record)
        self.replace_library(records)

    @Slot(str, result=str)
    def getDashboard(self, filters_json: str) -> str:
        try:
            filters = json.loads(filters_json or "{}")
            from animevault.ui.dashboard_stats import build_dashboard, normalize_dashboard_filters
            filters = normalize_dashboard_filters(filters)
            media_cache = getattr(self._owner, "_media_cache", None)
            source_id = id(media_cache) if media_cache is not None else None
            if source_id != self._dashboard_source_id:
                self._dashboard_source_id = source_id
                self._dashboard_revision += 1
                self._dashboard_cache.clear()
            cache_key = (
                self._dashboard_revision,
                json.dumps(filters, sort_keys=True, ensure_ascii=False),
            )
            cached = self._dashboard_cache.get(cache_key)
            if cached is not None:
                return cached
            records = (
                [*media_cache[0], *media_cache[1]]
                if media_cache is not None
                else list(self._records.values())
            )
            payload = json.dumps(
                build_dashboard(dashboard_records(records), filters),
                ensure_ascii=False,
                default=str,
            )
            if len(self._dashboard_cache) >= 32:
                self._dashboard_cache.pop(next(iter(self._dashboard_cache)))
            self._dashboard_cache[cache_key] = payload
            return payload
        except Exception as exc:
            logger.exception("Dashboard data request failed")
            return json.dumps({"error": str(exc), "updatedAt": None}, ensure_ascii=False)

    @Slot(str, result=str)
    def applyDashboardFilters(self, request_json: str) -> str:
        try:
            request = json.loads(request_json or "{}")
            if not isinstance(request, dict):
                raise ValueError("Dashboard query must be an object")
            from animevault.ui.dashboard_stats import (
                RADIAL_RANKINGS,
                normalize_dashboard_filters,
            )
            filters = normalize_dashboard_filters(request.get("filters", {}))
            ranking = request.get("ranking", "title_asc")
            valid_rankings = {key for key, _ in RADIAL_RANKINGS}
            if not isinstance(ranking, str) or ranking not in valid_rankings:
                raise ValueError("Unsupported dashboard ranking")
            handler = getattr(self._owner, "_apply_dashboard_filters", None)
            if not callable(handler):
                raise ValueError("The library view cannot apply dashboard filters")
            handler(filters, ranking)
            return json.dumps({"ok": True})
        except (json.JSONDecodeError, TypeError, ValueError) as exc:
            logger.warning("Invalid dashboard library query: %s", exc)
            return json.dumps({"ok": False, "error": str(exc)})
        except Exception as exc:
            logger.exception("Could not apply dashboard library query")
            return json.dumps({"ok": False, "error": str(exc)})

    @Slot(str, result=str)
    def getLocalization(self, locale: str) -> str:
        from animevault.ui.settings_service import LocalizationService
        return json.dumps(LocalizationService.get_catalog(locale), ensure_ascii=False)

    @Slot()
    def refreshDashboard(self) -> None:
        self._dashboard_revision += 1
        self._dashboard_cache.clear()
        self.dashboardChanged.emit()

    @Slot(result=str)
    def getCategory(self) -> str:
        return str(self._owner._category)

    @Slot(str, bool)
    def searchLibrary(self, query: str, natural: bool) -> None:
        """Route React search through AnimeVault's existing local search paths."""
        owner = self._owner
        query = str(query or "").strip()
        field = getattr(owner, "_search_field", None)
        if field is not None:
            was_blocked = field.blockSignals(True)
            try:
                field.setText(query)
            finally:
                field.blockSignals(was_blocked)
        owner._on_search_mode_changed("natural" if natural else "standard")
        if natural:
            if query:
                owner._on_natural_search_submitted(query)
            else:
                owner._on_search_cleared()
        else:
            owner._on_search_changed(query)


    @Slot(result=str)
    def getLanguage(self) -> str:
        settings = getattr(self._owner, "_saved_settings", None)
        from animevault.ui.settings_service import LocalizationService
        return LocalizationService.normalize_locale(
            getattr(settings, "language", {}).get("lang", "en")
        )

    @Slot(result=int)
    def getSelectedCount(self) -> int:
        return len(self._selected)

    @Slot(result=str)
    def getSelectedIds(self) -> str:
        return json.dumps(sorted(self._selected), ensure_ascii=False)

    @Slot(result=bool)
    def getSelectionMode(self) -> bool:
        return self._selection_mode

    @Slot(result=bool)
    def getRetryAvailable(self) -> bool:
        return bool(getattr(self._owner, "_failed_items", []))

    @Slot(bool, int)
    def setMenuOpen(self, opened: bool, item_count: int) -> None:
        height = max(60, min(560, 100 + max(0, int(item_count)) * 44)) if opened else 60
        self._owner._set_menu_bar_height(height)

    @Slot(str)
    def menuAction(self, action: str) -> None:
        owner = self._owner
        if not isinstance(action, str):
            logger.error("Invalid menu action argument: %r", action)
            return

        if action.startswith("category:"):
            category = action.partition(":")[2]
            if category in {"anime", "manga", "manhwa", "manhua"}:
                owner._on_category_changed(category)
                owner._show_library()
            return

        # 1) Validate against the canonical action registry.
        if action not in self.CANONICAL_ACTIONS:
            logger.error(
                "Unknown menu action: %s (canonical set: %s)", action,
                sorted(self.CANONICAL_ACTIONS),
            )
            return

        # 2) Resolve the handler lazily. A missing/renamed owner method is
        #    reported and skipped; it must not prevent unrelated actions.
        method_name, args = self.MENU_ACTION_SPECS.get(action, (None, ()))
        if method_name is None:
            logger.error("No handler registered for canonical action: %s", action)
            return
        handler = getattr(owner, method_name, None)
        if not callable(handler):
            logger.error(
                "Action handler unavailable: %s for action %s (owner=%s)",
                method_name, action, type(owner).__name__,
            )
            return

        def invoke() -> None:
            try:
                if args:
                    handler(*args)
                else:
                    handler()
            except Exception as exc:
                # Fail-safe: log detail server-side, show a user-friendly message.
                logger.exception("Failed to execute menuAction %s", action)
                try:
                    QMessageBox.critical(
                        owner, "Action failed",
                        f"Could not complete the action. Please try again.\n\n"
                        f"Details: {exc.__class__.__name__}",
                    )
                except Exception:
                    pass

        # 3) Execute with diagnostic logging (no bare tracebacks to UI).
        logger.info(
            "menuAction: action=%s handler=%s owner=%s",
            action, method_name, type(owner).__name__,
        )
        if action in self.DEFERRED_MENU_ACTIONS:
            QTimer.singleShot(0, invoke)
        else:
            invoke()

    @Slot(result=str)
    def getLibrary(self) -> str:
        if self._library_json is None:
            self._library_json = json.dumps(self._cards, ensure_ascii=False)
        return self._library_json

    @Slot(str)
    def openRecord(self, record_key: str) -> None:
        record = self._records.get(record_key)
        if record is not None:
            self._owner._on_details(record)

    @Slot(str)
    def editRecord(self, record_key: str) -> None:
        record = self._records.get(record_key)
        if record is not None:
            self._owner._on_edit(record)

    @Slot()
    def openRecommendations(self) -> None:
        self._owner._show_recommendations()

    @Slot(str)
    def showMenu(self, record_key: str) -> None:
        record = self._records.get(record_key)
        if record is None:
            return

        menu = self._card_action_menu()
        if menu.isVisible():
            menu.hide()
        self._card_menu_record = record
        menu.popup(QCursor.pos())

    def _card_action_menu(self) -> QMenu:
        if self._card_menu is None:
            menu = QMenu(self._owner)
            for label, action in (
                ("View Details", "details"),
                ("Edit", "edit"),
                ("Fetch / Refresh Metadata", "refresh"),
            ):
                menu.addAction(label).setData(action)
            menu.addSeparator()
            menu.addAction("Delete").setData("delete")
            menu.triggered.connect(self._on_card_menu_action)
            self._card_menu = menu
        localize = getattr(self._owner, "_apply_native_localization", None)
        if callable(localize):
            localize()
        return self._card_menu

    @Slot(QAction)
    def _on_card_menu_action(self, action: QAction) -> None:
        record = self._card_menu_record
        if record is None:
            return
        action_name = action.data()
        if action_name == "details":
            self.detailRequested.emit(record.id)
        elif action_name == "edit":
            self._owner._on_edit(record)
        elif action_name == "refresh":
            self._owner._on_refresh_one(record)
        elif action_name == "delete":
            self._owner._on_delete_one(record)

    @Slot(str, bool)
    def setSelected(self, record_key: str, selected: bool) -> None:
        if record_key not in self._records:
            return
        if selected:
            self._selected.add(record_key)
        else:
            self._selected.discard(record_key)
        self._emit_selection_state()

    @Slot(str, bool)
    def setSelectedMany(self, record_keys_json: str, selected: bool) -> None:
        try:
            record_keys = json.loads(record_keys_json or "[]")
        except json.JSONDecodeError:
            logger.warning("Ignoring invalid selected-records payload")
            return
        if not isinstance(record_keys, list) or any(not isinstance(key, str) for key in record_keys):
            logger.warning("Ignoring malformed selected-records payload")
            return
        existing_keys = set(record_keys).intersection(self._records)
        if selected:
            self._selected.update(existing_keys)
        else:
            self._selected.difference_update(existing_keys)
        self._emit_selection_state()

    @Slot()
    def clearSelected(self) -> None:
        self._selected.clear()
        self._emit_selection_state()

    def _emit_selection_state(self) -> None:
        self._owner._on_web_selection_changed(self.selected_records())
        self.selectionChanged.emit(len(self._selected))

    @Slot(bool)
    def setSelectionMode(self, enabled: bool) -> None:
        self._selection_mode = bool(enabled)
        if not self._selection_mode:
            self._selected.clear()
        self._owner._on_web_selection_mode_changed(self._selection_mode)
        self._owner._on_web_selection_changed(self.selected_records())
        self.selectionChanged.emit(len(self._selected))
        self.selectionModeChanged.emit(self._selection_mode)

    def update_poster(self, item_id: int, path: str) -> None:
        for record in self._records.values():
            if getattr(record, "id", None) != item_id:
                continue
            if str(_value(record, "category", "") or "").casefold() in {"manga", "manhwa", "manhua"}:
                record.cover_path = path
            else:
                record.poster_path = path
            self.update_record(record)
            break

    def selected_records(self) -> list[Any]:
        return [self._records[key] for key in self._selected if key in self._records]

    # ── Bridge contract validation ───────────────────────────────
    def validate_contract(self, required_slots: list[str], required_signals: list[str]) -> list[str]:
        """Validate that the bridge exposes all required slots and signals.

        Returns a list of missing names (empty list means contract is satisfied).
        """
        missing = []
        for name in required_slots:
            if not hasattr(self, name) or not callable(getattr(self, name)):
                missing.append(name)
        for name in required_signals:
            if not hasattr(self, name):
                missing.append(name)
        return missing



Bridge = LibraryBridge


class AnimeWebView(QWebEngineView):
    """Embedded React surface, with a Vite URL override for development."""

    # Required slots/signals for the library bridge contract
    _LIBRARY_BRIDGE_SLOTS = [
        "getLibrary", "getDashboard", "getLocalization", "refreshDashboard", "getCategory",
        "searchLibrary",

        "applyDashboardFilters",
        "getLanguage",
        "getSelectedCount", "getRetryAvailable", "setMenuOpen", "menuAction",
        "getSelectedIds", "getSelectionMode", "setSelectedMany", "clearSelected",
        "openRecord", "editRecord", "openRecommendations", "showMenu", "setSelected",
        "setSelectionMode", "update_poster", "replace_library", "libraryChanged",
        "dashboardChanged", "selectionChanged", "selectionModeChanged",
        "categoryChanged", "retryAvailableChanged",
    ]
    _LIBRARY_BRIDGE_SIGNALS = [
        "libraryChanged", "dashboardChanged", "languageChanged", "selectionChanged",
        "selectionModeChanged", "categoryChanged", "retryAvailableChanged",
    ]

    # Required settings bridge contract
    _SETTINGS_BRIDGE_SLOTS = [
        "getSettings", "setSettings", "settingsAction", "getVersion",
        "getLocalization", "getLanguages", "apply_settings", "closeSettings",
    ]
    _SETTINGS_BRIDGE_SIGNALS = ["settingsChanged", "settingsApplied", "actionTriggered", "closeRequested"]

    def __init__(self, owner: Any, bridge: QObject | None = None, surface: str = "library") -> None:
        super().__init__(owner)
        if bridge is None:
            bridge = LibraryBridge(owner)
        self.bridge = bridge
        self._surface = surface
        if surface == "settings":
            self._validate_bridge_contract(self.bridge, self._SETTINGS_BRIDGE_SLOTS, self._SETTINGS_BRIDGE_SIGNALS)
        else:
            self._validate_bridge_contract(self.bridge, self._LIBRARY_BRIDGE_SLOTS, self._LIBRARY_BRIDGE_SIGNALS)
        self.channel = QWebChannel(self.page())
        self.channel.registerObject("bridge", self.bridge)
        self.page().setWebChannel(self.channel)
        settings = self.settings()
        settings.setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessFileUrls, True)
        settings.setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessRemoteUrls, False)
        dev_url = os.environ.get("ANIMEVAULT_DEV_URL", "").strip()
        page = Path(__file__).parent / "web" / "dist" / "index.html"
        url = QUrl(dev_url) if dev_url else QUrl.fromLocalFile(str(page.resolve()))
        self.loadFinished.connect(self._log_frontend_load_result)
        query = QUrlQuery(url)
        if surface != "library":
            query.addQueryItem("surface", surface)
            url.setQuery(query)
            self.page().setBackgroundColor(QColor(0, 0, 0, 0))
            self.setStyleSheet("background: transparent;")
        else:
            self.page().setBackgroundColor(QColor("#0b1020"))
        self.setUrl(url)
        from PySide6.QtWebEngineCore import QWebEngineScript
        js_error = QWebEngineScript()
        js_error.setSourceUrl(QUrl.fromLocalFile(str(Path(__file__).parent / "web" / "js-error.js")))
        js_error.setInjectionPoint(QWebEngineScript.DocumentCreation)
        js_error.setRunsOnSubFrames(False)
        self.page().scripts().insert(js_error)

    def _log_frontend_load_result(self, loaded: bool) -> None:
        if self._surface != "library":
            return
        if not loaded:
            message = (
                "Frontend: React/WebView failed to load; Loaded bundle: "
                f"{self.url().toString()}; Tier presentation: unavailable"
            )
            logger.error(message)
            write_frontend_diagnostic(message)
            return
        if os.environ.get("ANIMEVAULT_DEV_URL", "").strip():
            write_frontend_diagnostic(
                "Frontend: React/WebView; Loaded bundle: "
                f"{self.url().toString()}; Build identifier: dev-server; "
                "Build timestamp: provided by Vite; Tier presentation: source-enabled"
            )
            return
        index_path = Path(__file__).parent / "web" / "dist" / "index.html"
        try:
            info = frontend_build_info(index_path)
        except (OSError, UnicodeError):
            logger.exception("Could not inspect the loaded WebView frontend bundle: %s", index_path)
            return
        write_frontend_diagnostic(
            "Frontend: React/WebView; "
            f"Loaded bundle: {info['path']}; "
            f"Build identifier: {info['build_id']}; "
            f"Build timestamp: {info['build_timestamp']}; "
            f"Tier presentation: {'enabled' if info['tier_presentation'] else 'not detected'}"
        )

    @classmethod
    def _validate_bridge_contract(cls, bridge: QObject, required_slots: list[str], required_signals: list[str]) -> None:
        """Validate the bridge contract; raise on missing methods/signals."""
        missing = bridge.validate_contract(required_slots, required_signals)
        if missing:
            raise RuntimeError(f"Bridge contract validation failed: missing {missing}")
