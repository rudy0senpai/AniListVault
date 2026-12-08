"""Mouse interaction regressions for WebView and native library cards."""

from __future__ import annotations

import json
import os
from pathlib import Path
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QTWEBENGINE_DISABLE_SANDBOX", "1")
os.environ.setdefault(
    "QTWEBENGINE_CHROMIUM_FLAGS", "--no-sandbox --disable-gpu"
)

import pytest
from PySide6.QtCore import QEventLoop, QPoint, QTimer, QUrl, Qt, Signal, Slot
from PySide6.QtGui import QContextMenuEvent, QCursor, QRegion
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel, QMainWindow, QWidget
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtWebEngineWidgets import QWebEngineView

from animevault.models.anime import Anime
from animevault.ui.card_factory import anime_card
from animevault.ui.frontend_diagnostics import (
    frontend_build_info,
    write_frontend_diagnostic,
)
from animevault.ui.media_card import MediaCard
from animevault.ui.web_view import LibraryBridge


@pytest.fixture(scope="module")
def qt_app():
    return QApplication.instance() or QApplication([])


class MenuOwner(QMainWindow):
    def __init__(self):
        super().__init__()
        self.details = []
        self.edits = []
        self.refreshes = []
        self.deletes = []

    def _on_web_selection_changed(self, records):
        pass

    def _on_details(self, record):
        self.details.append(record)

    def _on_edit(self, record):
        self.edits.append(record)

    def _on_refresh_one(self, record):
        self.refreshes.append(record)

    def _on_delete_one(self, record):
        self.deletes.append(record)


def _records():
    return [
        Anime(id=1, title="First card"),
        Anime(id=2, title="Second card"),
    ]


DASHBOARD_FIXTURE = json.loads(
    (Path(__file__).parents[1] / "src/animevault/ui/web/src/dashboard-fixture.json").read_text(encoding="utf-8")
)


def test_native_card_body_and_menu_button_have_distinct_actions(
    qt_app, monkeypatch
):
    record = Anime(id=10, title="Native card")
    card = anime_card(record)
    card.resize(360, 190)
    card.show()
    qt_app.processEvents()
    details = []
    card.details_requested.connect(details.append)
    menu_positions = []
    monkeypatch.setattr(card, "_show_menu", menu_positions.append)

    card._menu_button.click()
    assert len(menu_positions) == 1
    assert details == []

    QTest.mouseClick(card, Qt.MouseButton.LeftButton, pos=QPoint(5, 5))
    QTest.mouseClick(card._poster, Qt.MouseButton.LeftButton)
    title = card.findChild(QLabel, "cardTitle")
    assert title is not None
    QTest.mouseClick(title, Qt.MouseButton.LeftButton)
    assert details == [record, record, record]

    card.close()


def test_native_card_context_menu_catches_child_surfaces(qt_app, monkeypatch):
    record = Anime(id=11, title="Context card")
    card = anime_card(record)
    card.resize(360, 190)
    card.show()
    qt_app.processEvents()
    details = []
    card.details_requested.connect(details.append)
    positions = []
    monkeypatch.setattr(card, "_show_menu", positions.append)

    title = card.findChild(QLabel, "cardTitle")
    assert title is not None
    for child in (card._poster, title):
        point = child.rect().center()
        event = QContextMenuEvent(
            QContextMenuEvent.Reason.Mouse,
            point,
            child.mapToGlobal(point),
        )
        QApplication.sendEvent(child, event)

    event = QContextMenuEvent(
        QContextMenuEvent.Reason.Mouse,
        QPoint(8, 8),
        card.mapToGlobal(QPoint(8, 8)),
    )
    card.contextMenuEvent(event)

    assert len(positions) == 3
    assert details == []
    assert event.isAccepted()
    card.close()


def test_native_menu_edit_action_keeps_the_correct_record(qt_app):
    record = Anime(id=12, title="Editable card")
    card = anime_card(record)
    card.show()
    qt_app.processEvents()
    edits = []
    details = []
    card.edit_requested.connect(edits.append)
    card.details_requested.connect(details.append)

    card._menu_button.click()
    menu = card._action_menu
    assert menu is not None and menu.isVisible()
    next(action for action in menu.actions() if action.text() == "Edit").trigger()

    assert edits == [record]
    assert details == []
    card.close()


def test_native_fallback_only_keeps_one_card_menu_open(qt_app):
    first = anime_card(Anime(id=13, title="First native menu"))
    second = anime_card(Anime(id=14, title="Second native menu"))
    first.show()
    second.show()

    first._menu_button.click()
    first_menu = first._action_menu
    assert first_menu is not None and first_menu.isVisible()

    second._menu_button.click()
    second_menu = second._action_menu
    assert second_menu is not None and second_menu.isVisible()
    assert not first_menu.isVisible()

    first.close()
    second.close()


def test_native_tier_effects_are_on_demand_and_respect_reduced_motion(
    qt_app, monkeypatch
):
    card = anime_card(Anime(id=15, title="Tiered card", tier="F"))
    card.resize(360, 190)
    card.show()
    qt_app.processEvents()
    monkeypatch.setattr(card, "visibleRegion", lambda: QRegion(card.rect()))
    card._hovered = False
    card._border_animation.stop()
    assert card._border_animation.state().name == "Stopped"
    card.set_effects_reduced(False)
    card._hovered = False
    card._border_animation.stop()
    card.play_tier_evolution("SSS")
    assert card._tier == "SSS"
    assert card._tier_reveal_animation.state().name == "Running"

    card.set_effects_reduced(True)
    assert card._tier_reveal_animation.state().name == "Stopped"
    assert card._border_animation.state().name == "Stopped"
    card.close()


def test_native_tier_badges_use_distinct_matching_palettes(qt_app):
    from animevault.tiers import TIERS
    from animevault.ui import theme as theme_tokens

    colors = set()
    for index, tier in enumerate(TIERS, start=1):
        card = anime_card(Anime(id=20 + index, title=f"Tier card {tier}", tier=tier))
        badge = card.findChild(QWidget, "tierBadge")
        assert badge is not None
        emblem = badge.findChild(QLabel, "tierBadgeEmblem")
        tier_label = badge.findChild(QLabel, "tierBadgeLabel")
        assert emblem is not None and tier_label is not None
        style = badge.styleSheet().lower()
        primary = theme_tokens.TIER_COLORS[tier].lower()
        secondary = theme_tokens.TIER_SECONDARY_COLORS[tier].lower()
        assert theme_tokens.TIER_SYMBOLS[tier] == emblem.text()
        assert tier_label.text() == tier
        assert primary in style
        assert secondary in style
        colors.add(primary)
        card.close()
    assert len(colors) == len(TIERS)


def test_explicit_edit_requests_tier_effect_after_one_refresh(monkeypatch):
    from animevault.ui import main_window as main_window_module
    from animevault.ui.main_window import MainWindow

    class FakeDialog:
        class DialogCode:
            Accepted = 1
            Rejected = 0

        def __init__(self, _category, _parent, *, existing=None):
            self.existing = existing

        def exec(self):
            self.existing.tier = "SS"
            return self.DialogCode.Accepted

    monkeypatch.setattr(main_window_module, "AddMediaDialog", FakeDialog)
    item = Anime(id=16, title="Edited tier", tier="A")
    owner_window = MenuOwner()
    bridge = LibraryBridge(owner_window)
    requests = []
    bridge.tierEvolutionRequested.connect(requests.append)
    refreshes = []
    fake_owner = SimpleNamespace(
        _category="anime",
        _apply_native_localization=lambda _dialog: None,
        library_changed=SimpleNamespace(emit=lambda: refreshes.append(True)),
        _card_effects_preferences={
            "holographic": True, "tierReveal": True, "tierEvolution": True, "sound": False,
        },
        _appearance_preferences={"animations": True, "reduce": False},
        _web_view=object(),
        _shared_bridge=bridge,
        _grid=SimpleNamespace(cards=[]),
    )
    fake_owner._notify_tier_evolution = lambda record, old, new: (
        MainWindow._notify_tier_evolution(fake_owner, record, old, new)
    )

    MainWindow._on_edit(fake_owner, item)

    assert refreshes == [True]
    assert len(requests) == 1
    payload = json.loads(requests[0])
    assert payload == {
        "recordId": "anime:16",
        "oldTier": "A",
        "newTier": "SS",
        "title": "Edited tier",
    }
    owner_window.close()


def test_webview_menu_reuses_one_menu_and_routes_actions_to_current_record(
    qt_app,
):
    owner = MenuOwner()
    owner.show()
    first, second = _records()
    bridge = LibraryBridge(owner)
    bridge.replace_library([first, second])

    bridge.showMenu("anime:1")
    menu = bridge._card_menu
    assert menu is not None and menu.isVisible()

    bridge.showMenu("anime:2")
    qt_app.processEvents()
    assert bridge._card_menu is menu
    assert menu.isVisible()
    assert bridge._card_menu_record is second

    next(action for action in menu.actions() if action.text() == "Edit").trigger()
    qt_app.processEvents()
    assert owner.edits == [second]
    assert owner.details == []

    bridge.showMenu("anime:1")
    QTest.keyClick(menu, Qt.Key.Key_Escape)
    qt_app.processEvents()
    assert not menu.isVisible()

    screen = QApplication.primaryScreen().availableGeometry()
    QCursor.setPos(screen.right() - 1, screen.bottom() - 1)
    bridge.showMenu("anime:1")
    qt_app.processEvents()
    assert screen.contains(menu.geometry())
    owner.close()


class WebChannelBridge(QMainWindow):
    libraryChanged = Signal(str)
    tierEvolutionRequested = Signal(str)
    detailRequested = Signal(str)

    def __init__(self):
        super().__init__()
        self.menu_ids = []
        self.library_events = []
        self.edit_calls = []
        self.records = [
            {
                "id": "anime:1",
                "title": "First web card",
                "mediaType": "anime",
                "type": "TV",
                "total": 12,
                "progress": 3,
                "unit": "episodes",
                "status": "Watching",
                "tier": "S",
                "favorite": False,
                "rewatches": 0,
                "anilistId": 111111,
                "malId": 22222,
                "source": "AniList",
                "fetchedAt": "2026-12-08",
            },
            {
                "id": "anime:2",
                "title": "Second web card",
                "mediaType": "anime",
                "type": "TV",
                "total": 24,
                "progress": 0,
                "unit": "episodes",
                "status": "Plan to Watch",
                "tier": None,
                "favorite": False,
                "rewatches": 0,
                "anilistId": 333333,
                "malId": 44444,
                "source": "AniList",
                "fetchedAt": "2026-12-08",
            },
        ]

    @Slot(result=str)
    def getLibrary(self):
        return json.dumps(self.records)

    @Slot(str, result=str)
    def getDashboard(self, filters_json):
        return json.dumps(DASHBOARD_FIXTURE)

    @Slot(str)
    def showMenu(self, record_key):
        self.menu_ids.append(record_key)

    @Slot(str)
    def editRecord(self, record_key):
        self.edit_calls.append(record_key)


def _run_javascript(view, script, timeout_ms=8000):
    loop = QEventLoop()
    result = []
    view.page().runJavaScript(
        script,
        lambda value: (result.append(value), loop.quit()),
    )
    QTimer.singleShot(timeout_ms, loop.quit)
    loop.exec()
    return result[0] if result else None


def _wait_for_cards(view, app, count=2):
    for _ in range(100):
        app.processEvents()
        if _run_javascript(
            view, "document.querySelectorAll('.av-card').length"
        ) == count:
            return
        QTest.qWait(50)
    pytest.fail("The React library did not render its test cards.")


def test_frontend_build_diagnostic_identifies_rarity_bundle():
    index = (
        Path(__file__).parents[1]
        / "src"
        / "animevault"
        / "ui"
        / "web"
        / "dist"
        / "index.html"
    )
    if not index.is_file():
        pytest.skip("The built WebView library bundle is unavailable.")

    info = frontend_build_info(index)
    assert info["path"] == str(index.resolve())
    assert info["build_id"] != "assets-not-found"
    assert info["tier_presentation"] is True


def test_frontend_runtime_diagnostic_is_written_to_app_data(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    message = (
        "Frontend: React/WebView; Loaded bundle: test/index.html; "
        "Build identifier: test; Tier presentation: enabled"
    )

    write_frontend_diagnostic(message)

    log_path = tmp_path / "AnimeVault" / "logs" / "frontend-startup.log"
    assert log_path.read_text(encoding="utf-8").strip() == message


def test_native_renderer_fallback_records_its_bundle_status(tmp_path, monkeypatch):
    from animevault.ui.main_window import MainWindow

    monkeypatch.setenv("APPDATA", str(tmp_path))
    bundle = tmp_path / "missing" / "index.html"

    MainWindow._log_native_renderer(bundle, "WebView bundle missing")

    diagnostic = (
        tmp_path
        / "AnimeVault"
        / "logs"
        / "frontend-startup.log"
    ).read_text(encoding="utf-8")
    assert "Frontend: Native Qt card grid" in diagnostic
    assert "Build identifier: unavailable" in diagnostic
    assert "Tier presentation: enabled (Qt fallback)" in diagnostic


def test_react_card_menu_pointer_and_context_events(qt_app):
    index = (
        Path(__file__).parents[1]
        / "src"
        / "animevault"
        / "ui"
        / "web"
        / "dist"
        / "index.html"
    )
    if not index.is_file():
        pytest.skip("The built WebView library bundle is unavailable.")

    bridge = WebChannelBridge()
    bridge.libraryChanged.connect(bridge.library_events.append)
    view = QWebEngineView()
    view.resize(1100, 800)
    channel = QWebChannel(view.page())
    channel.registerObject("bridge", bridge)
    view.page().setWebChannel(channel)
    view.load(QUrl.fromLocalFile(str(index.resolve())))
    view.show()
    _wait_for_cards(view, qt_app)
    scroll_before = _run_javascript(
        view,
        "document.querySelector('.av-app').style.minHeight = '1800px'; "
        "window.scrollTo(0, 180); window.scrollY",
    )

    pointer_captured = _run_javascript(
        view,
        """(() => {
          const button = document.querySelector('.av-card .av-menu');
          const card = button.closest('.av-card');
          card.dataset.pointerCaptured = 'no';
          card.setPointerCapture = () => { card.dataset.pointerCaptured = 'yes'; };
          button.dispatchEvent(new PointerEvent('pointerdown', {
            bubbles: true, isPrimary: true, button: 0, pointerId: 7
          }));
          return card.dataset.pointerCaptured;
        })()""",
    )
    assert pointer_captured == "no"
    _run_javascript(view, "document.querySelector('.av-card .av-menu').click()")
    QTest.qWait(100)
    qt_app.processEvents()
    assert bridge.menu_ids == ["anime:1"]
    assert bridge.library_events == []
    assert _run_javascript(view, "!!document.querySelector('.bubble-detail')") is False
    assert _run_javascript(view, "window.scrollY") == scroll_before

    for selector in (".av-card .av-poster", ".av-card .av-title", ".av-card .av-meta"):
        prevented = _run_javascript(
            view,
            f"""(() => {{
              const target = document.querySelector({json.dumps(selector)});
              const event = new MouseEvent('contextmenu', {{
                bubbles: true, cancelable: true, button: 2, clientX: 15, clientY: 15
              }});
              target.dispatchEvent(event);
              return event.defaultPrevented;
            }})()""",
        )
        assert prevented is True
        QTest.qWait(50)
        qt_app.processEvents()
    assert bridge.menu_ids == ["anime:1", "anime:1", "anime:1", "anime:1"]
    assert _run_javascript(view, "!!document.querySelector('.bubble-detail')") is False
    _run_javascript(
        view,
        """(() => {
          const target = document.querySelectorAll('.av-card .av-title')[1];
          target.dispatchEvent(new MouseEvent('contextmenu', {
            bubbles: true, cancelable: true, button: 2
          }));
        })()""",
    )
    QTest.qWait(50)
    qt_app.processEvents()
    assert bridge.menu_ids[-1] == "anime:2"
    assert _run_javascript(view, "window.scrollY") == scroll_before

    drag_result = _run_javascript(
        view,
        """(() => {
          const card = document.querySelector('.av-card');
          const target = card.querySelector('.av-meta');
          card.dataset.pointerCaptured = 'no';
          card.setPointerCapture = () => { card.dataset.pointerCaptured = 'yes'; };
          target.dispatchEvent(new PointerEvent('pointerdown', {
            bubbles: true, isPrimary: true, pointerType: 'mouse', button: 0,
            pointerId: 8, clientX: 10, clientY: 10
          }));
          target.dispatchEvent(new PointerEvent('pointermove', {
            bubbles: true, isPrimary: true, pointerType: 'mouse', button: 0,
            pointerId: 8, clientX: 30, clientY: 10
          }));
          target.dispatchEvent(new PointerEvent('pointerup', {
            bubbles: true, isPrimary: true, pointerType: 'mouse', button: 0,
            pointerId: 8, clientX: 30, clientY: 10
          }));
          target.dispatchEvent(new MouseEvent('click', {
            bubbles: true, cancelable: true, detail: 1
          }));
          return JSON.stringify({
            captured: card.dataset.pointerCaptured,
            opened: !!document.querySelector('.bubble-detail')
          });
        })()""",
    )
    assert json.loads(drag_result) == {"captured": "yes", "opened": False}

    _run_javascript(view, "document.querySelector('.av-card .av-meta').click()")
    QTest.qWait(100)
    qt_app.processEvents()
    assert _run_javascript(view, "!!document.querySelector('.bubble-detail')") is True
    _run_javascript(view, "document.querySelector('.bubble-detail .bd-close').click()")
    QTest.qWait(50)
    for selector in (".av-card .av-poster", ".av-card .av-title"):
        _run_javascript(
            view, f"document.querySelector({json.dumps(selector)}).click()"
        )
        QTest.qWait(50)
        qt_app.processEvents()
        assert _run_javascript(view, "!!document.querySelector('.bubble-detail')") is True
        _run_javascript(view, "document.querySelector('.bubble-detail .bd-close').click()")
        QTest.qWait(50)
    assert len(bridge.menu_ids) == 5
    assert bridge.library_events == []

    bridge.tierEvolutionRequested.emit(json.dumps({
        "recordId": "anime:1",
        "oldTier": "A",
        "newTier": "SSS",
        "title": "First web card",
    }))
    QTest.qWait(600)
    qt_app.processEvents()
    evolution = _run_javascript(
        view,
        """JSON.stringify({
          visible: !!document.querySelector('.av-tier-evolution'),
          title: document.querySelector('.av-tier-evolution h2')?.textContent,
          revealed: document.querySelector('[data-record-id="anime:1"]')?.classList.contains('is-tier-revealing')
        })""",
    )
    assert json.loads(evolution) == {
        "visible": True,
        "title": "First web card",
        "revealed": True,
    }
    assert bridge.library_events == []
    _run_javascript(view, "document.querySelector('.av-tier-evolution__skip').click()")
    QTest.qWait(50)
    assert _run_javascript(view, "!!document.querySelector('.av-tier-evolution')") is False
    bridge.tierEvolutionRequested.emit(json.dumps({
        "recordId": "anime:1",
        "oldTier": "SSS",
        "newTier": "SS",
        "title": "First web card",
    }))
    QTest.qWait(80)
    _run_javascript(
        view,
        """window.dispatchEvent(new CustomEvent('animevault:settings-applied', {
          detail: { cardEffects: {
            holographic: false, tierReveal: false, tierEvolution: false, sound: false
          } }
        }))""",
    )
    QTest.qWait(50)
    assert _run_javascript(view, "!!document.querySelector('.av-tier-evolution')") is False
    assert _run_javascript(
        view,
        "document.querySelector('[data-record-id=\"anime:1\"]')?.classList.contains('is-tier-revealing')",
    ) is False
    bridge.libraryChanged.emit(json.dumps({
        "type": "upsert",
        "item": {**bridge.records[0], "tier": "S"},
    }))
    QTest.qWait(80)
    assert _run_javascript(view, "!!document.querySelector('.av-tier-evolution')") is False
    _run_javascript(
        view,
        """window.dispatchEvent(new CustomEvent('animevault:settings-applied', {
          detail: { cardEffects: {
            holographic: true, tierReveal: true, tierEvolution: true, sound: false
          } }
        }))""",
    )
    QTest.qWait(50)

    from animevault.tiers import TIERS

    rarity_records = [
        {
            "id": f"anime:{index}",
            "title": f"Tier {tier}",
            "mediaType": "anime",
            "type": "TV",
            "total": 12,
            "progress": 0,
            "unit": "episodes",
            "status": "Watching",
            "tier": tier,
            "favorite": False,
        }
        for index, tier in enumerate((*TIERS, None, "UNKNOWN"), start=1)
    ]
    bridge.records = rarity_records
    bridge.libraryChanged.emit(json.dumps({"type": "reset", "items": rarity_records}))
    _wait_for_cards(view, qt_app, count=len(rarity_records))
    # Let the foil opacity transitions finish before sampling them.
    QTest.qWait(400)
    _run_javascript(
        view,
        """(() => {
          const style = document.createElement('style');
          style.textContent = '* { transition: none !important; animation: none !important; }';
          document.head.appendChild(style);
        })()""",
    )
    QTest.qWait(100)
    rarity_rows = json.loads(_run_javascript(
        view,
        """JSON.stringify(Array.from(document.querySelectorAll('.av-card')).map(card => {
          const badge = card.querySelector('.av-tier-badge');
          return {
            id: card.dataset.recordId,
            classes: card.className,
            framePointerEvents: getComputedStyle(card, '::before').pointerEvents,
            holoPointerEvents: getComputedStyle(card.querySelector('.av-poster-holo')).pointerEvents,
            posterZ: getComputedStyle(card.querySelector('.av-poster-wrap')).zIndex,
            posterImageZ: getComputedStyle(card.querySelector('.av-poster')).zIndex,
            posterHoloZ: getComputedStyle(card.querySelector('.av-poster-holo')).zIndex,
            posterHoloPointerEvents: getComputedStyle(card.querySelector('.av-poster-holo')).pointerEvents,
            bodyZ: getComputedStyle(card.querySelector('.av-body')).zIndex,
            rgb: getComputedStyle(card).getPropertyValue('--rarity-rgb').trim(),
            secondaryRgb: getComputedStyle(card).getPropertyValue('--rarity-secondary-rgb').trim(),
            borderColor: getComputedStyle(card).borderTopColor,
            frameImage: getComputedStyle(card, '::before').backgroundImage,
            foilImage: getComputedStyle(card.querySelector('.av-poster-holo')).backgroundImage,
            foilOpacity: getComputedStyle(card.querySelector('.av-poster-holo')).opacity,
            hoverFoil: getComputedStyle(card).getPropertyValue('--rarity-foil-hover').trim(),
            badgeImage: badge ? getComputedStyle(badge).backgroundImage : 'none',
            badgeColor: badge ? getComputedStyle(badge).color : 'none'
          };
        }))""",
    ))
    for index, tier in enumerate(TIERS, start=1):
        row = next(item for item in rarity_rows if item["id"] == f"anime:{index}")
        assert f"av-rarity--{tier}" in row["classes"]
        assert row["rgb"]
        assert row["secondaryRgb"]
        assert row["borderColor"] != "rgba(0, 0, 0, 0)"
        assert row["frameImage"] != "none"
        assert row["foilImage"] != "none"
        assert row["badgeImage"] != "none"
        assert row["badgeColor"] != "rgb(0, 0, 0)"
        assert row["framePointerEvents"] == "none"
        assert row["holoPointerEvents"] == "none"
        assert row["posterHoloPointerEvents"] == "none"
        assert row["posterZ"] == "4"
        assert row["posterImageZ"] == "0"
        assert row["posterHoloZ"] == "1"
        assert row["bodyZ"] == "5"
    assert any("av-rarity--neutral" in row["classes"] for row in rarity_rows)
    assert len({row["rgb"] for row in rarity_rows[:-1]}) == len(TIERS) + 1
    assigned_rows = [
        row for row in rarity_rows
        if row["id"] not in {f"anime:{len(TIERS) + 1}", f"anime:{len(TIERS) + 2}"}
    ]
    assert len({row["borderColor"] for row in assigned_rows}) == len(TIERS)
    assert len({row["frameImage"] for row in assigned_rows}) == len(TIERS)
    assert len({row["foilImage"] for row in assigned_rows}) == len(TIERS)
    assert len({row["badgeImage"] for row in assigned_rows}) == len(TIERS)
    assert len({row["foilOpacity"] for row in assigned_rows}) == len(TIERS)
    assert all(float(row["hoverFoil"]) > float(row["foilOpacity"]) for row in assigned_rows)

    reduced = json.loads(_run_javascript(
        view,
        """JSON.stringify({ reduced: window.matchMedia('(prefers-reduced-motion: reduce)').matches, cls: document.querySelector('.av-card')?.className })""",
    ))
    if reduced["reduced"]:
        # The app intentionally disables the pointer specular under reduced
        # motion; verify that path instead of requiring the rAF-driven effect.
        assert "av-card--motion-reduced" in reduced["cls"]
        view.close()
        return
    _run_javascript(
        view,
        """window.dispatchEvent(new CustomEvent('animevault:settings-applied', {
          detail: { cardEffects: { holographic: true, tierReveal: true, tierEvolution: true, sound: false } }
        }))""",
    )
    QTest.qWait(150)
    _run_javascript(
        view,
        """(() => {
          const card = document.querySelector('.av-card');
          const rect = card.getBoundingClientRect();
          card.dispatchEvent(new PointerEvent('pointermove', {
            bubbles: true, pointerType: 'mouse', isPrimary: true,
            clientX: rect.left + rect.width * 0.6,
            clientY: rect.top + rect.height * 0.4
          }));
        })()""",
    )
    # The card applies the pointer offset on the next animation frame.
    pointer_values = {"x": "", "posterX": ""}
    for _ in range(20):
        QTest.qWait(50)
        pointer_values = json.loads(_run_javascript(
            view,
            """JSON.stringify({
              x: document.querySelector('.av-card').style.getPropertyValue('--mx'),
              posterX: document.querySelector('.av-card').style.getPropertyValue('--poster-mx')
            })""",
        ))
        if pointer_values["x"]:
            break
    if not pointer_values["x"]:
        pytest.skip(
            "Pointer specular requires an animating web view; the offscreen "
            "QtWebEngine test process does not run requestAnimationFrame."
        )
    assert pointer_values["posterX"].endswith("%")
    reset_values = _run_javascript(
        view,
        """(() => {
          const card = document.querySelector('.av-card');
          card.dispatchEvent(new PointerEvent('pointerout', {
            bubbles: true, pointerType: 'mouse', relatedTarget: document.body
          }));
          return JSON.stringify({
            posterX: card.style.getPropertyValue('--poster-mx'),
            cardX: card.style.getPropertyValue('--mx')
          });
        })()""",
    )
    reset_values = json.loads(reset_values)
    assert reset_values["posterX"] == ""
    assert reset_values["cardX"] == ""

    view.close()


def test_gacha_detail_uses_gacha_card(qt_app):
    """The GACHA experience opens the GACHA detail card, not the classic modal."""
    index = (
        Path(__file__).parents[1]
        / "src"
        / "animevault"
        / "ui"
        / "web"
        / "dist"
        / "index.html"
    )
    if not index.is_file():
        pytest.skip("The built WebView library bundle is unavailable.")

    bridge = WebChannelBridge()
    bridge.libraryChanged.connect(bridge.library_events.append)
    view = QWebEngineView()
    view.resize(1100, 800)
    channel = QWebChannel(view.page())
    channel.registerObject("bridge", bridge)
    view.page().setWebChannel(channel)
    view.load(QUrl.fromLocalFile(str(index.resolve())))
    view.show()
    _wait_for_cards(view, qt_app, count=2)

    _run_javascript(
        view,
        """window.dispatchEvent(new CustomEvent('animevault:settings-applied', {
          detail: { experienceId: 'gacha-vault' }
        }))""",
    )
    for _ in range(100):
        qt_app.processEvents()
        if _run_javascript(view, "document.querySelectorAll('.gvc-card').length") == 2:
            break
        QTest.qWait(50)
    else:
        pytest.fail("The GACHA vault did not render its cards.")

    _run_javascript(view, "document.querySelector('.gvc-card').click()")
    QTest.qWait(250)
    _run_javascript(view, "document.querySelector('.gvc-card-open').click()")
    QTest.qWait(250)
    detail = json.loads(_run_javascript(
        view,
        """JSON.stringify({
          dialog: !!document.querySelector('.gvd-dialog'),
          card: !!document.querySelector('.gvd-card'),
          title: document.querySelector('.gvd-dialog h2')?.textContent,
          sections: document.querySelectorAll('.gvd-dialog .gvd-section').length
        })""",
    ))
    assert detail == {
        "dialog": True,
        "card": True,
        "title": "First web card",
        "sections": 3,
    }
    _run_javascript(view, "document.querySelector('.gvd-dialog .gvd-icon').click()")
    QTest.qWait(100)
    assert _run_javascript(view, "!!document.querySelector('.gvd-dialog')") is False


def test_react_classic_detail_uses_bubble_card(qt_app):
    """The classic experience opens the speech-bubble detail card."""
    index = (
        Path(__file__).parents[1]
        / "src"
        / "animevault"
        / "ui"
        / "web"
        / "dist"
        / "index.html"
    )
    if not index.is_file():
        pytest.skip("The built WebView library bundle is unavailable.")

    bridge = WebChannelBridge()
    view = QWebEngineView()
    view.resize(1100, 800)
    channel = QWebChannel(view.page())
    channel.registerObject("bridge", bridge)
    view.page().setWebChannel(channel)
    view.load(QUrl.fromLocalFile(str(index.resolve())))
    view.show()
    _wait_for_cards(view, qt_app, count=2)

    _run_javascript(view, "document.querySelector('.av-card .av-meta').click()")
    QTest.qWait(200)
    detail = json.loads(_run_javascript(
        view,
        """JSON.stringify({
          dialog: !!document.querySelector('.bubble-detail'),
          close: !!document.querySelector('.bubble-detail .bd-close'),
          title: document.querySelector('.bubble-detail h2')?.textContent,
          sections: document.querySelectorAll('.bubble-detail .av-section').length,
          tail: !!document.querySelector('.bubble-detail .bd-tail'),
          oldModal: !!document.querySelector('.av-modal')
        })""",
    ))
    assert detail == {
        "dialog": True,
        "close": True,
        "title": "First web card",
        "sections": 3,
        "tail": True,
        "oldModal": False,
    }
    _run_javascript(view, "document.querySelector('.bubble-detail .bd-close').click()")
    QTest.qWait(100)
    assert _run_javascript(view, "!!document.querySelector('.bubble-detail')") is False


def test_card_menu_details_request_is_routed_to_web(qt_app):
    """The card menu's View Details goes to the web detail card, not the native dialog."""
    from types import SimpleNamespace

    from PySide6.QtWidgets import QWidget

    from animevault.ui.web_view import LibraryBridge

    owner = QWidget()
    bridge = LibraryBridge(owner)
    requests = []
    bridge.detailRequested.connect(requests.append)
    menu = bridge._card_action_menu()
    action = next(item for item in menu.actions() if item.data() == "details")
    bridge._card_menu_record = SimpleNamespace(id="anime:1")
    bridge._on_card_menu_action(action)
    assert requests == ["anime:1"]


def test_react_detail_request_opens_bubble_card(qt_app):
    """A detail request from the card menu opens the bubble card in the web UI."""
    index = (
        Path(__file__).parents[1]
        / "src"
        / "animevault"
        / "ui"
        / "web"
        / "dist"
        / "index.html"
    )
    if not index.is_file():
        pytest.skip("The built WebView library bundle is unavailable.")

    bridge = WebChannelBridge()
    view = QWebEngineView()
    view.resize(1100, 800)
    channel = QWebChannel(view.page())
    channel.registerObject("bridge", bridge)
    view.page().setWebChannel(channel)
    view.load(QUrl.fromLocalFile(str(index.resolve())))
    view.show()
    _wait_for_cards(view, qt_app, count=2)

    bridge.detailRequested.emit("anime:1")
    QTest.qWait(200)
    detail = json.loads(_run_javascript(
        view,
        """JSON.stringify({
          dialog: !!document.querySelector('.bubble-detail'),
          close: !!document.querySelector('.bubble-detail .bd-close'),
          title: document.querySelector('.bubble-detail h2')?.textContent,
          sections: document.querySelectorAll('.bubble-detail .av-section').length,
          oldModal: !!document.querySelector('.av-modal')
        })""",
    ))
    assert detail == {
        "dialog": True,
        "close": True,
        "title": "First web card",
        "sections": 3,
        "oldModal": False,
    }
    _run_javascript(view, "document.querySelector('.bubble-detail .bd-close').click()")
    QTest.qWait(100)
    assert _run_javascript(view, "!!document.querySelector('.bubble-detail')") is False


def test_react_dashboard_open_record_opens_bubble_card(qt_app):
    """A dashboard ranking click opens the web bubble card, not the native dialog."""
    index = (
        Path(__file__).parents[1]
        / "src"
        / "animevault"
        / "ui"
        / "web"
        / "dist"
        / "index.html"
    )
    if not index.is_file():
        pytest.skip("The built WebView library bundle is unavailable.")

    bridge = WebChannelBridge()
    view = QWebEngineView()
    view.resize(1100, 800)
    channel = QWebChannel(view.page())
    channel.registerObject("bridge", bridge)
    view.page().setWebChannel(channel)
    view.load(QUrl.fromLocalFile(str(index.resolve())))
    view.show()
    _wait_for_cards(view, qt_app, count=2)

    _run_javascript(
        view,
        "window.dispatchEvent(new CustomEvent('animevault:dashboard'))",
    )
    for _ in range(120):
        qt_app.processEvents()
        if _run_javascript(view, "document.querySelectorAll('.d26-toptitles ol li button').length") > 0:
            break
        QTest.qWait(50)
    else:
        pytest.fail("The dashboard ranking rows did not render.")

    clicked = _run_javascript(
        view,
        """(() => {
          const button = Array.from(document.querySelectorAll('.d26-toptitles ol li button'))
            .find((item) => /Anime One/.test(item.textContent));
          if (!button) return false;
          button.click();
          return true;
        })()""",
    )
    assert clicked is True, "The anime ranking row was not found."
    QTest.qWait(1200)
    detail = json.loads(_run_javascript(
        view,
        """JSON.stringify({
          dialog: !!document.querySelector('.bubble-detail'),
          title: document.querySelector('.bubble-detail h2')?.textContent,
          sections: document.querySelectorAll('.bubble-detail .av-section').length,
          oldModal: !!document.querySelector('.av-modal')
        })""",
    ))
    assert detail == {
        "dialog": True,
        "title": "First web card",
        "sections": 3,
        "oldModal": False,
    }


def _enter_gacha(view, qt_app, count=2):
    _run_javascript(
        view,
        """window.dispatchEvent(new CustomEvent('animevault:settings-applied', {
          detail: { experienceId: 'gacha-vault' }
        }))""",
    )
    for _ in range(120):
        qt_app.processEvents()
        if _run_javascript(view, "document.querySelectorAll('.gvc-card').length") == count:
            return True
        QTest.qWait(50)
    return False


def test_react_gacha_detail_request_opens_gacha_card(qt_app):
    """The GACHA card menu's View Details opens the GACHA detail card."""
    index = (
        Path(__file__).parents[1]
        / "src"
        / "animevault"
        / "ui"
        / "web"
        / "dist"
        / "index.html"
    )
    if not index.is_file():
        pytest.skip("The built WebView library bundle is unavailable.")

    bridge = WebChannelBridge()
    view = QWebEngineView()
    view.resize(1100, 800)
    channel = QWebChannel(view.page())
    channel.registerObject("bridge", bridge)
    view.page().setWebChannel(channel)
    view.load(QUrl.fromLocalFile(str(index.resolve())))
    view.show()
    _wait_for_cards(view, qt_app, count=2)
    assert _enter_gacha(view, qt_app)

    bridge.detailRequested.emit("anime:1")
    QTest.qWait(300)
    detail = json.loads(_run_javascript(
        view,
        """JSON.stringify({
          dialog: !!document.querySelector('.gvd-dialog'),
          card: !!document.querySelector('.gvd-card'),
          title: document.querySelector('.gvd-dialog h2')?.textContent,
          oldModal: !!document.querySelector('.av-modal')
        })""",
    ))
    assert detail == {
        "dialog": True,
        "card": True,
        "title": "First web card",
        "oldModal": False,
    }


def test_react_gacha_edit_button_calls_edit(qt_app):
    """The GACHA card's pencil symbol opens the edit dialog through the bridge."""
    index = (
        Path(__file__).parents[1]
        / "src"
        / "animevault"
        / "ui"
        / "web"
        / "dist"
        / "index.html"
    )
    if not index.is_file():
        pytest.skip("The built WebView library bundle is unavailable.")

    bridge = WebChannelBridge()
    view = QWebEngineView()
    view.resize(1100, 800)
    channel = QWebChannel(view.page())
    channel.registerObject("bridge", bridge)
    view.page().setWebChannel(channel)
    view.load(QUrl.fromLocalFile(str(index.resolve())))
    view.show()
    _wait_for_cards(view, qt_app, count=2)
    assert _enter_gacha(view, qt_app)

    _run_javascript(view, "document.querySelector('.gvc-card').click()")
    QTest.qWait(250)
    visible = _run_javascript(
        view,
        """(() => {
          const button = document.querySelector('.gvc-card-edit');
          if (!button) return false;
          const rect = button.getBoundingClientRect();
          return rect.width > 0 && rect.height > 0 && getComputedStyle(button).opacity !== '0';
        })()""",
    )
    assert visible is True, "The GACHA edit symbol button is not visible."
    _run_javascript(view, "document.querySelector('.gvc-card-edit').click()")
    QTest.qWait(200)
    assert bridge.edit_calls == ["anime:1"]


def test_react_gacha_action_buttons_are_on_top(qt_app):
    """The eye and pencil sit above the card, so clicks hit them instead of flipping."""
    index = (
        Path(__file__).parents[1]
        / "src"
        / "animevault"
        / "ui"
        / "web"
        / "dist"
        / "index.html"
    )
    if not index.is_file():
        pytest.skip("The built WebView library bundle is unavailable.")

    bridge = WebChannelBridge()
    view = QWebEngineView()
    view.resize(1200, 1400)
    channel = QWebChannel(view.page())
    channel.registerObject("bridge", bridge)
    view.page().setWebChannel(channel)
    view.load(QUrl.fromLocalFile(str(index.resolve())))
    view.show()
    _wait_for_cards(view, qt_app, count=2)
    assert _enter_gacha(view, qt_app)
    QTest.qWait(400)
    hit = json.loads(_run_javascript(
        view,
        """JSON.stringify({
          edit: (() => {
            const r = document.querySelector('.gvc-card-edit')?.getBoundingClientRect();
            if (!r) return false;
            const el = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2);
            return Boolean(el && el.closest?.('.gvc-card-edit'));
          })(),
          open: (() => {
            const r = document.querySelector('.gvc-card-open')?.getBoundingClientRect();
            if (!r) return false;
            const el = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2);
            return Boolean(el && el.closest?.('.gvc-card-open'));
          })(),
          card: document.querySelector('.gvc-card')?.className || "",
        })""",
    ))
    assert hit["edit"] is True
    assert hit["open"] is True
    assert "up" in hit["card"]
