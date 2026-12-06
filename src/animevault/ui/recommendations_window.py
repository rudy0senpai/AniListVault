"""Separate top-level 'Recommendations' window: React UI in QWebEngineView + QWebChannel.

    from .recommendations_window import open_recommendations
    win = open_recommendations(self, library_provider, state_dir)
    win.addRequested.connect(self.add_planned_from_json)
"""
from __future__ import annotations

import html
import json
import logging
import os
import threading
from pathlib import Path

from PySide6.QtCore import QObject, QRunnable, QThreadPool, QUrl, Qt, Signal, Slot
from PySide6.QtGui import QColor, QDesktopServices
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineSettings
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QMainWindow

from animevault.services.recommender_service import RecService
from animevault.ui.settings_service import Settings, SettingsService

logger = logging.getLogger(__name__)

WEB_ROOT = Path(__file__).parent / "recommendations_web"
DIST = WEB_ROOT / "dist" / "index.html"
_WIN: RecommendationsWindow | None = None


def _ui_preferences_script(settings: Settings) -> str:
    """Pass the independent experience and colour palette into the React surface."""
    payload = json.dumps({
        "experienceId": getattr(settings, "experienceId", "classic"),
        "themeId": getattr(settings, "themeId", "midnight"),
        "appearance": {"colors": dict(getattr(settings, "colors", {}))},
    }, ensure_ascii=False)
    return f"""(() => {{
      const s = {payload};
      window.AV_settings = s;
      const root = document.documentElement;
      const c = s.appearance.colors || {{}};
      const set = (name, value) => value && root.style.setProperty(name, value);
      set('--av-bg', c.bg || '#0a0c10');
      set('--av-text', c.text || c.fg || '#e8eaf0');
      set('--av-surface', c.surface || '#191c24');
      set('--av-accent', c.accent || '#a3eee2');
      set('--av-secondary', c.secondary || '#c7b6ff');
      root.classList.toggle('av-experience-gacha', s.experienceId === 'gacha-vault');
      const bg = String(c.bg || '#0a0c10').replace('#', '');
      const hex = bg.length === 3 ? [...bg].map((part) => part + part).join('') : bg;
      const value = parseInt(hex, 16);
      const rgb = Number.isFinite(value) ? [(value >> 16) & 255, (value >> 8) & 255, value & 255] : [10, 12, 16];
      const linear = (part) => {{ const n = part / 255; return n <= 0.04045 ? n / 12.92 : Math.pow((n + 0.055) / 1.055, 2.4); }};
      const luminance = 0.2126 * linear(rgb[0]) + 0.7152 * linear(rgb[1]) + 0.0722 * linear(rgb[2]);
      root.classList.toggle('av-light', luminance >= 0.45);
      document.dispatchEvent(new CustomEvent('animevault:settings-applied', {{ detail: s }}));
    }})();"""


class _WorkerSignals(QObject):
    progress = Signal(str)
    finished = Signal(str)
    error = Signal(str)
    done = Signal()


class _RecWorker(QRunnable):
    def __init__(self, service: RecService, mode: str, force: bool, signals: _WorkerSignals) -> None:
        super().__init__()
        self.setAutoDelete(True)
        self.service = service
        self.mode = mode
        self.force = force
        self.signals = signals

    def _safe_emit(self, sig, *args) -> None:
        try:
            sig.emit(*args)
        except RuntimeError:
            pass

    def run(self) -> None:
        try:
            payload = self.service.run(
                self.mode,
                force=self.force,
                progress=lambda msg: self._safe_emit(self.signals.progress, msg),
            )
            self._safe_emit(self.signals.finished, json.dumps(payload, default=str))
        except Exception as exc:
            logger.exception("Recommendation worker failed: %s", exc)
            self._safe_emit(self.signals.error, str(exc) or exc.__class__.__name__)
        finally:
            self._safe_emit(self.signals.done)


class _RecWebPage(QWebEnginePage):
    """WebEngine page that forwards JS console messages to the Python logger."""

    def javaScriptConsoleMessage(self, level, message, lineNumber, sourceID) -> None:  # noqa: N802
        if level == QWebEnginePage.JavaScriptConsoleMessageLevel.ErrorMessageLevel:
            logger.error("Recommendations JS error (%s:%s): %s", sourceID, lineNumber, message)
        elif level == QWebEnginePage.JavaScriptConsoleMessageLevel.WarningMessageLevel:
            logger.warning("Recommendations JS warning (%s:%s): %s", sourceID, lineNumber, message)
        else:
            logger.debug("Recommendations JS (%s:%s): %s", sourceID, lineNumber, message)


class _PosterSignals(QObject):
    ready = Signal(int, str)


class _PosterWorker(QRunnable):
    def __init__(self, service: RecService, cid: int) -> None:
        super().__init__()
        self.setAutoDelete(True)
        self.service = service
        self.cid = cid
        self.signals = _PosterSignals()

    def run(self) -> None:
        try:
            uri = self.service.resolve_poster(self.cid)
        except Exception:
            uri = ""
        self.signals.ready.emit(self.cid, uri or "")


class RecBridge(QObject):
    progress = Signal(str)
    result = Signal(str)
    error = Signal(str)
    posterReady = Signal(int, str)
    addRequested = Signal(str)
    closeRequested = Signal()

    def __init__(self, service: RecService, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.service = service
        self._mode = "balanced"
        self._busy = False
        self._pending: tuple[str, bool] | None = None
        self._closing = False
        self._lock = threading.Lock()
        self._pool = QThreadPool.globalInstance()
        self._active_workers: set[_RecWorker] = set()

    def shutdown(self) -> None:
        with self._lock:
            self._closing = True
            self._pending = None

    def _start(self, mode: str, force: bool = False) -> None:
        with self._lock:
            if self._closing:
                return
            if self._busy:
                self._pending = (mode, force or bool(self._pending and self._pending[1]))
                return
            self._busy = True

        signals = _WorkerSignals(self)
        worker = _RecWorker(self.service, mode, force, signals)
        self._active_workers.add(worker)
        signals.progress.connect(self._on_worker_progress)
        signals.finished.connect(self._on_worker_finished)
        signals.error.connect(self._on_worker_error)
        signals.done.connect(lambda w=worker, s=signals: self._on_worker_done(w, s))
        self._pool.start(worker)

    @Slot(str)
    def _on_worker_progress(self, msg: str) -> None:
        if not self._closing:
            self.progress.emit(msg)

    @Slot(str)
    def _on_worker_finished(self, payload_json: str) -> None:
        if not self._closing:
            self.result.emit(payload_json)

    @Slot(str)
    def _on_worker_error(self, message: str) -> None:
        if not self._closing:
            self.error.emit(message)

    def _on_worker_done(self, worker: _RecWorker, signals: _WorkerSignals | None = None) -> None:
        self._active_workers.discard(worker)
        if signals is not None:
            signals.deleteLater()
        with self._lock:
            nxt = None if self._closing else self._pending
            self._pending = None
            self._busy = False
        if nxt:
            self._start(*nxt)

    def validate_contract(self, required_slots: list[str], required_signals: list[str]) -> list[str]:
        """Return a list of missing slots or signals compared to the Qt metaObject."""
        mo = self.metaObject()
        present_slots: set[str] = set()
        present_signals: set[str] = set()
        for i in range(mo.methodCount()):
            m = mo.method(i)
            name = bytes(m.name()).decode("utf-8", errors="ignore")
            if m.methodType() == m.MethodType.Slot:
                present_slots.add(name)
            elif m.methodType() == m.MethodType.Signal:
                present_signals.add(name)

        missing: list[str] = []
        for s in required_slots:
            if s not in present_slots:
                missing.append(f"slot:{s}")
        for sig in required_signals:
            if sig not in present_signals:
                missing.append(f"signal:{sig}")
        return missing

    @Slot(str, bool)
    def load(self, mode: str, force: bool) -> None:
        self._mode = mode
        self._start(mode, force)

    @Slot(str, int)
    def feedback(self, action: str, cid: int) -> None:
        self.service.feedback(action, cid)
        if action in ("like", "dislike"):
            self._start(self._mode)

    @Slot(int)
    def addToLibrary(self, cid: int) -> None:
        cand = self.service.candidate(cid)
        if cand:
            self.service.feedback("hide", cid)
            self.addRequested.emit(json.dumps(cand, default=str))

    @Slot(int)
    def resolvePoster(self, cid: int) -> None:
        with self._lock:
            if self._closing:
                return
        worker = _PosterWorker(self.service, cid)
        worker.signals.ready.connect(self._on_poster_ready)
        self._pool.start(worker)

    @Slot(int, str)
    def _on_poster_ready(self, cid: int, uri: str) -> None:
        if not self._closing:
            self.posterReady.emit(cid, uri)

    @Slot(str)
    def openExternal(self, url: str) -> None:
        if url.startswith("https://anilist.co/"):
            QDesktopServices.openUrl(QUrl(url))

    @Slot()
    def closeWindow(self) -> None:
        self.closeRequested.emit()


def _error_html(title: str, detail: str, command: str | None = None) -> str:
    cmd_block = (
        f"<pre style='background:#161c33;padding:12px 14px;border-radius:10px;border:1px solid #2b355c;"
        f"color:#b9c7ff;overflow:auto;font-size:13px'>{html.escape(command)}</pre>"
        if command
        else ""
    )
    return (
        "<!doctype html><html><body style='margin:0;background:#0d1120;color:#eef2ff;"
        "font-family:Segoe UI,system-ui,sans-serif;display:grid;place-items:center;min-height:100vh'>"
        "<div style='max-width:640px;padding:28px;border-radius:16px;background:rgba(255,255,255,0.05);"
        "border:1px solid rgba(255,255,255,0.12)'>"
        f"<h2 style='margin:0 0 10px'>{html.escape(title)}</h2>"
        f"<p style='margin:0 0 14px;color:#b8c2e0;line-height:1.5'>{html.escape(detail)}</p>"
        f"{cmd_block}</div></body></html>"
    )


class RecommendationsWindow(QMainWindow):
    addRequested = Signal(str)

    def __init__(self, library_provider, state_dir, parent=None) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        self.setWindowTitle("AnimeVault — Recommendations")
        self.resize(1240, 860)
        self.setMinimumSize(760, 560)

        self.service = RecService(state_dir, library_provider)
        self.bridge = RecBridge(self.service, self)
        self.bridge.addRequested.connect(self.addRequested)
        self.bridge.closeRequested.connect(self.close)

        self.view = QWebEngineView(self)
        self._page = _RecWebPage(self.view)
        self._page.setBackgroundColor(QColor("#0d1120"))
        settings = self._page.settings()
        settings.setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessRemoteUrls, True)
        settings.setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessFileUrls, True)
        self.view.setPage(self._page)

        self.channel = QWebChannel(self._page)
        self.channel.registerObject("recs", self.bridge)
        self._page.setWebChannel(self.channel)
        self.setCentralWidget(self.view)

        self.view.loadStarted.connect(self._on_load_started)
        self.view.loadProgress.connect(self._on_load_progress)
        self.view.loadFinished.connect(self._on_load_finished)
        self.view.renderProcessTerminated.connect(self._on_render_terminated)

        self._load_frontend()

    def _load_frontend(self) -> None:
        dev = os.environ.get("ANIMEVAULT_DEV_URL")
        if dev:
            self._target_url = QUrl(dev)
            self.view.load(self._target_url)
            return

        if not DIST.exists():
            msg = f"Built recommendations frontend not found at:\n{DIST}"
            logger.error(msg)
            self.view.setHtml(
                _error_html(
                    "Recommendations UI Not Built",
                    msg,
                    f'cd "{WEB_ROOT}" && npm install && npm run build',
                )
            )
            return

        self._target_url = QUrl.fromLocalFile(str(DIST.resolve()))
        self.view.load(self._target_url)

    def _on_load_started(self) -> None:
        logger.debug("Recommendations view loadStarted")

    def _on_load_progress(self, pct: int) -> None:
        logger.debug("Recommendations view loadProgress: %d%%", pct)

    def _on_load_finished(self, ok: bool) -> None:
        if ok:
            logger.info("Recommendations view loaded successfully.")
            self.apply_ui_preferences()
        else:
            logger.error("Recommendations view failed to load: %s", getattr(self, "_target_url", ""))
            self.view.setHtml(
                _error_html(
                    "Failed to Load Recommendations UI",
                    f"Could not load {getattr(self, '_target_url', QUrl()).toString()}",
                )
            )


    def apply_ui_preferences(self, settings: Settings | None = None) -> None:
        """Apply presentation preferences without changing recommendation data."""
        try:
            current = settings or SettingsService().load()
            self.view.page().runJavaScript(_ui_preferences_script(current))
        except Exception:
            logger.exception("Could not apply appearance preferences to recommendations")

    def _on_render_terminated(self, status, exit_code: int) -> None:
        logger.error("Recommendations WebEngine render process terminated: status=%s code=%s", status, exit_code)
        self.view.setHtml(
            _error_html(
                "Recommendations Renderer Crashed",
                f"The WebEngine renderer terminated unexpectedly (exit code {exit_code}).",
            )
        )

    def closeEvent(self, event) -> None:  # noqa: N802
        global _WIN
        self.bridge.shutdown()
        if _WIN is self:
            _WIN = None
        super().closeEvent(event)


def _clear_win(_obj=None) -> None:
    global _WIN
    _WIN = None


def open_recommendations(parent, library_provider, state_dir):
    """Open (or raise) the single Recommendations window."""
    global _WIN
    if _WIN is not None:
        try:
            _WIN.show()
            _WIN.raise_()
            _WIN.activateWindow()
            return _WIN
        except RuntimeError:
            _WIN = None

    _WIN = RecommendationsWindow(library_provider, state_dir, parent)
    _WIN.destroyed.connect(_clear_win)
    _WIN.show()
    _WIN.raise_()
    _WIN.activateWindow()
    return _WIN
