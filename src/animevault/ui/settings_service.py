"""Centralized settings service for AnimeVault.

Replaces the old ``ThemeSettingsDialog`` with a comprehensive settings
system covering appearance, library, notifications, data storage, metadata,
recommendations, performance, language and about sections.

Settings are persisted to a JSON file in the user's app data directory,
with QSettings retained for legacy appearance preferences. This gives
single-source-of-truth semantics and survives application restarts.
"""

from __future__ import annotations

import json
import logging
import os
import subprocess
import sys
import threading
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from animevault import __version__
from animevault.media_types import MEDIA_ANIME, MEDIA_MANGA, MEDIA_MANHWA, MEDIA_MANHUA

logger = logging.getLogger(__name__)

# ── Paths ────────────────────────────────────────────────────────

_APP_DIR = Path(os.environ.get("APPDATA", Path.home() / ".local")) / "AnimeVault"
_SETTINGS_DIR = _APP_DIR / "config"
_SETTINGS_FILE = _SETTINGS_DIR / "settings.json"
_DEFAULTS_BACKUP_DIR = _APP_DIR / "backups"
_CACHE_DIR = _APP_DIR / "cache" / "posters"


# ── Default settings ─────────────────────────────────────────────

def default_values() -> dict[str, Any]:
    """Return the full default settings dictionary."""
    from .theme import ACCENT, ACCENT_DIM, ACCENT_VIOLET, TEXT_PRIMARY, TEXT_SECONDARY

    return {
        # Appearance
        "themeId": "midnight",
        "experienceId": "classic",
        "colors": {
            "accent": ACCENT,
            "secondary": ACCENT_VIOLET,
            "bg": "#0b1020",
            "surface": "#131a2e",
            "text": TEXT_PRIMARY,
        },
        "customThemes": [],
        "glass": 70,
        "animations": True,
        "reduce": False,
        "cardEffects": {
            "holographic": True,
            "tierReveal": True,
            "tierEvolution": True,
            "sound": False,
        },

        # Library
        "library": {
            "view": "Grid",
            "progress": True,
            "confirmDelete": True,
            "autoComplete": False,
        },

        # Notifications
        "notifications": {
            "episodes": True,
            "reminders": False,
            "lead": "1 day before",
            "badge": True,
        },

        # Data & Storage
        "data": {
            "autoBackup": True,
            "every": "Weekly",
            "keep": 7,
            "backupNow": False,
            "clearCache": False,
        },

        # Metadata
        "metadata": {
            "source": "AniList",
            "onStart": False,
            "overwrite": False,
            "autoRetry": True,
        },

        # Recommendations
        "recommendations": {
            "basis": "Both",
            "count": 20,
            "hidePlanned": True,
            "adult": False,
        },

        # Performance
        "performance": {
            "gpu": True,
            "cache": 500,
            "lazy": True,
            "virtual": True,
        },

        # Language
        "language": {
            "lang": "en",
            "titles": "Romaji",
            "date": "DD/MM/YYYY",
        },

        # About
        "about": {
            "version": __version__,
            "update": False,
            "licenses": False,
        },

        # Frontend preferences not yet mapped to native behavior are preserved.
        "values": {},
    }


# ── Settings dataclass ───────────────────────────────────────────

def should_auto_complete(progress: int, total: int | None, enabled: bool) -> bool:
    """Return whether reaching the known total should mark an item complete."""
    if not enabled or total is None or isinstance(total, bool) or total <= 0:
        return False
    if isinstance(progress, bool):
        return False
    return int(progress) >= int(total)

@dataclass
class Settings:
    """Typed settings model.\n\n    All fields are optional with defaults; missing keys are filled
    from defaults. Validation is performed in :meth:`validate`.
    """

    # Appearance
    themeId: str = "midnight"
    experienceId: str = "classic"
    colors: dict[str, str] = field(default_factory=lambda: default_values()["colors"])
    customThemes: list[dict[str, Any]] = field(default_factory=list)
    glass: int = 70
    animations: bool = True
    reduce: bool = False
    cardEffects: dict[str, Any] = field(
        default_factory=lambda: default_values()["cardEffects"]
    )

    # Library
    library: dict[str, Any] = field(default_factory=lambda: default_values()["library"])

    # Notifications
    notifications: dict[str, Any] = field(default_factory=lambda: default_values()["notifications"])

    # Data & Storage
    data: dict[str, Any] = field(default_factory=lambda: default_values()["data"])

    # Metadata
    metadata: dict[str, Any] = field(default_factory=lambda: default_values()["metadata"])

    # Recommendations
    recommendations: dict[str, Any] = field(default_factory=lambda: default_values()["recommendations"])

    # Performance
    performance: dict[str, Any] = field(default_factory=lambda: default_values()["performance"])

    # Language
    language: dict[str, Any] = field(default_factory=lambda: default_values()["language"])

    # About
    about: dict[str, Any] = field(default_factory=lambda: default_values()["about"])

    # Additional UI values are retained for forward-compatible persistence.
    values: dict[str, Any] = field(default_factory=dict)

    def validate(self) -> None:
        """Validate all settings. Raises ValueError on invalid values."""
        if not isinstance(self.experienceId, str) or self.experienceId not in {"classic", "gacha-vault"}:
            raise ValueError("experienceId must be 'classic' or 'gacha-vault'")
        # Glass intensity 0-100
        if not 0 <= self.glass <= 100:
            raise ValueError(f"glass must be 0-100, got {self.glass}")
        # Cache size 100-2000 MB
        if not 100 <= self.performance.get("cache", 500) <= 2000:
            raise ValueError(f"cache size must be 100-2000, got {self.performance.get('cache')}")
        # Backups to keep 1-30
        keep = self.data.get("keep", 7)
        if not 1 <= keep <= 30:
            raise ValueError(f"backups to keep must be 1-30, got {keep}")
        # Recommendation count 5-50, step 5
        count = self.recommendations.get("count", 20)
        if not 5 <= count <= 50 or count % 5 != 0:
            raise ValueError(f"recommendation count must be 5-50 (step 5), got {count}")

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Settings":
        """Build settings from bridge values and nested persisted sections."""
        data = dict(data)
        defaults = default_values()
        sections = ("library", "notifications", "data", "metadata",
                    "recommendations", "performance", "language", "about",
                    "cardEffects")
        for section in sections:
            data[section] = {**defaults[section], **(data.get(section) or {})}
        extra_values = dict(data.get("values") or {})
        for key, value in extra_values.items():
            section, dot, name = key.partition(".")
            if dot and section in sections and name in defaults[section]:
                data[section][name] = value
        data["language"]["lang"] = LocalizationService.normalize_locale(
            data["language"].get("lang")
        )
        if "language.lang" in extra_values:
            extra_values["language.lang"] = LocalizationService.normalize_locale(
                extra_values["language.lang"]
            )
        data["values"] = extra_values
        for key in ("themeId", "experienceId", "glass", "animations", "reduce", "customThemes"):
            data.setdefault(key, defaults[key])
        data["colors"] = {**defaults["colors"], **(data.get("colors") or {})}
        return cls(**data)

    def to_dict(self) -> dict[str, Any]:
        """Serialize to a plain dict for JSON storage."""
        result = {
            "themeId": self.themeId,
            "experienceId": self.experienceId,
            "colors": self.colors,
            "customThemes": self.customThemes,
            "glass": self.glass,
            "animations": self.animations,
            "reduce": self.reduce,
        }
        for section in ("library", "notifications", "data", "metadata",
                        "recommendations", "performance", "language", "about",
                        "cardEffects"):
            result[section] = getattr(self, section)
        result["values"] = self.values
        return result


# ── Settings service ─────────────────────────────────────────────

class SettingsService:
    """Centralized settings service with QSettings + JSON persistence."""

    def __init__(self, app: Any | None = None) -> None:
        self._app = app
        self._settings = self._get_qsettings()
        self._data: Settings | None = None

    def _get_qsettings(self) -> "QSettings":
        from PySide6.QtCore import QSettings
        return QSettings("AnimeVault", "AnimeVault")

    def _load(self) -> dict[str, Any]:
        """Load raw settings from disk, merging with defaults and legacy QSettings."""
        raw = default_values()
        # 1. Try JSON file
        if _SETTINGS_FILE.is_file():
            try:
                raw.update(json.loads(_SETTINGS_FILE.read_text(encoding="utf-8")))
            except (json.JSONDecodeError, OSError) as exc:
                logger.warning("Failed to read settings JSON: %s", exc)
        # 2. Migrate legacy QSettings keys
        for key in self._settings.allKeys():
            if key.startswith("ui/"):
                # e.g. ui/glass_cards — map to appearance
                pass
        return raw

    def load(self) -> Settings:
        """Load and validate settings. Returns a validated Settings instance."""
        raw = self._load()
        merged = default_values()
        merged.update(raw)
        settings = Settings.from_dict(merged)
        settings.validate()
        self._data = settings
        return settings

    def save(self, settings: Settings) -> None:
        """Validate and persist settings."""
        settings.validate()
        self._data = settings
        _SETTINGS_DIR.mkdir(parents=True, exist_ok=True)
        _SETTINGS_FILE.write_text(json.dumps(settings.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")
        # Update legacy QSettings for appearance preferences
        self._settings.setValue("appearance/reduce_effects", settings.reduce)
        self._settings.setValue("appearance/liquid_glass", True)
        self._settings.sync()

    @property
    def data(self) -> Settings:
        """Current settings (load from disk if needed)."""
        if self._data is None:
            self.load()
        return self._data

    def get(self, key: str, default: Any = None) -> Any:
        """Get a setting value by dot-notation key (e.g. "library.view")."""
        path = key.split(".")
        data = self.data.to_dict()
        value: Any = data
        for part in path:
            if isinstance(value, dict):
                value = value.get(part, default)
            else:
                return default
        return value

    def set(self, key: str, value: Any) -> None:
        """Set a setting value and persist."""
        path = key.split(".")
        data = self.data.to_dict()
        target: dict[str, Any] = data
        for part in path[:-1]:
            target = target.setdefault(part, {})
        target[path[-1]] = value
        settings = Settings.from_dict(data)
        self.save(settings)


# ── Backup service ───────────────────────────────────────────────

class BackupService:
    """Database backup and retention management."""

    def __init__(self, app: Any | None = None) -> None:
        self._settings_service: SettingsService = SettingsService(app)
        self._db_path = self._resolve_db_path()

    def _resolve_db_path(self) -> Path:
        from animevault.database import database_path
        return database_path()

    def backup(self) -> Optional[Path]:
        """Create an immediate database backup. Returns the backup path."""
        if not self._db_path.exists():
            return None
        try:
            _DEFAULTS_BACKUP_DIR.mkdir(parents=True, exist_ok=True)
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_path = _DEFAULTS_BACKUP_DIR / f"animevault_{timestamp}.backup"
            # Use SQLite backup API for a safe, atomic copy
            import sqlite3
            with sqlite3.connect(str(self._db_path)) as src:
                with sqlite3.connect(str(backup_path)) as dst:
                    dst.backup(src)
            return backup_path
        except Exception as exc:
            logger.exception("Backup failed: %s", exc)
            return None

    def schedule(self) -> None:
        """Run scheduled backup if configured. Returns True if a backup was created."""
        settings = self._settings_service.load()
        if not settings.data.get("data", {}).get("autoBackup", False):
            return False
        freq = settings.data.get("data", {}).get("every", "Weekly")
        if freq == "Daily":
            self.backup()
        elif freq == "Weekly":
            from datetime import datetime
            if datetime.now().weekday() == 0:
                self.backup()
        elif freq == "Monthly":
            from datetime import datetime
            if datetime.now().day == 1:
                self.backup()
        return True

    def purge_old_backups(self, keep: int = 7) -> int:
        """Delete old backups beyond the retention limit. Returns number deleted."""
        if not _DEFAULTS_BACKUP_DIR.is_dir():
            return 0
        try:
            backups = sorted(_DEFAULTS_BACKUP_DIR.glob("animevault_*.backup"),
                            key=lambda p: p.stat().st_mtime, reverse=True)
            deleted = 0
            for backup in backups[keep:]:
                backup.unlink()
                deleted += 1
            return deleted
        except Exception as exc:
            logger.exception("Backup purge failed: %s", exc)
            return 0


# ── Cache service ────────────────────────────────────────────────

class CacheService:
    """Image cache management with LRU eviction."""

    def __init__(self, cache_dir: Path | None = None) -> None:
        self._cache_dir = cache_dir or _CACHE_DIR
        self._lock = threading.Lock()
        self._current_size = 0
        self._max_size = 500 * 1024 * 1024  # 500 MB default
        self._poster_cache: dict[str, Path] = {}
        self._load_cache_state()

    def _load_cache_state(self) -> None:
        """Load cache state from disk (simple approximation)."""
        if self._cache_dir.is_dir():
            total = 0
            for f in self._cache_dir.iterdir():
                if f.is_file():
                    total += f.stat().st_size
            self._current_size = total

    def set_max_size(self, max_mb: int) -> None:
        """Set the maximum cache size (in MB)."""
        self._max_size = max_mb * 1024 * 1024
        self._enforce_limit()

    def current_size(self) -> int:
        """Return current cache size in bytes."""
        return self._current_size

    def _enforce_limit(self) -> None:
        """Evict oldest files if over limit (simple size-based cleanup)."""
        with self._lock:
            if self._current_size <= self._max_size:
                return
            # Get files sorted by modification time (oldest first)
            files = []
            for f in self._cache_dir.iterdir():
                if f.is_file():
                    files.append((f.stat().st_mtime, f))
            files.sort()
            for _, f in files:
                if self._current_size <= self._max_size:
                    break
                try:
                    self._current_size -= f.stat().st_size
                    f.unlink()
                except Exception:
                    pass

    def clear(self) -> int:
        """Clear the entire cache. Returns number of files removed."""
        with self._lock:
            count = 0
            for f in self._cache_dir.iterdir():
                if f.is_file():
                    try:
                        f.unlink()
                        count += 1
                    except Exception:
                        pass
            self._current_size = 0
            return count


# ── Notification service ─────────────────────────────────────────

class NotificationService:
    """Desktop notification wrapper with fallback to in-app notifications."""

    def __init__(self, app: Any | None = None) -> None:
        self._enabled = True
        self._badge_count = 0
        self._episodes = True
        self._reminders = False

    def set_enabled(self, enabled: bool) -> None:
        self._enabled = enabled

    def set_episodes(self, enabled: bool) -> None:
        self._episodes = enabled

    def set_reminders(self, enabled: bool) -> None:
        self._reminders = enabled

    def new_episode_alert(self, title: str, episode: int) -> None:
        """Show a new episode notification."""
        if not self._enabled or not self._episodes:
            return
        self._show_notification(f"New episode alert", f"{title} — episode {episode} released")

    def release_reminder(self, title: str, date: str) -> None:
        """Show a release reminder."""
        if not self._enabled or not self._reminders:
            return
        self._show_notification(f"Release reminder", f"{title} releases on {date}")

    def _show_notification(self, title: str, message: str) -> None:
        """Platform notification with fallback to in-app."""
        try:
            from PySide6.QtGui import QGuiApplication
            from PySide6.QtWidgets import QApplication
            app = QApplication.instance()
            if app is not None and hasattr(app, "showNotification"):
                app.showNotification(title, message)
        except Exception as exc:
            logger.debug("Desktop notification unavailable: %s", exc)
            # Fallback: in-app toast notification
            self._in_app_toast(title, message)

    def _in_app_toast(self, title: str, message: str) -> None:
        """Fallback in-app notification."""
        from PySide6.QtWidgets import QApplication, QLabel
        app = QApplication.instance()
        if app is None:
            return
        toast = QLabel(f"<b>{title}</b><br>{message}")
        toast.setStyleSheet("background:rgba(163,238,226,0.2);color:#f4f6fb;border-radius:8px;padding:8px 12px;font-size:13px;")
        toast.setWindowFlags(Qt.ToolTip | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        toast.show()


# ── Update service ───────────────────────────────────────────────

class UpdateService:
    """Application update checker."""

    def __init__(self, app: Any | None = None) -> None:
        self._app = app
        # Default GitHub releases endpoint (configurable in ThemeSettingsDialog)
        self._releases_url = "https://api.github.com/repos/rudy0senpai/AniListVault/releases/latest"

    def check_for_updates(self) -> tuple[bool, str]:
        """Check for updates. Returns (has_update, version_string)."""
        import urllib.request
        import json
        try:
            req = urllib.request.Request(self._releases_url, headers={"User-Agent": "AnimeVault"})
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = json.loads(resp.read().decode())
                latest = data.get("tag_name", "")
                return (latest != __version__, latest)
        except Exception as exc:
            logger.exception("Update check failed: %s", exc)
            return (False, f"Error checking for updates: {exc}")

    def view_licenses(self) -> None:
        """Display the project's open-source licenses."""
        # Show a dialog with license info (basic implementation)
        from PySide6.QtWidgets import QMessageBox
        QMessageBox.information(
            None, "Open Source Licenses",
            "AnimeVault uses the following:\n\n"
            "• PySide6 (Qt for Python) — BSD-style license\n"
            "• SQLite — Public Domain\n"
            "• scikit-learn — BSD-style license\n"
            "• React/Vite — MIT license\n"
            "• Various npm packages — MIT/Apache-2.0\n\n"
            "See https://github.com/rudy0senpai/AniListVault for full details.",
        )


# ── Localization service ─────────────────────────────────────────

class LocalizationService:
    """Centralized localization for AnimeVault."""

    LANGUAGE_LABELS = {
        "en": "English",
        "hi": "हिन्दी",
        "ja": "日本語",
        "ko": "한국어",
        "zh-Hans": "简体中文",
        "es": "Español",
        "ar": "العربية",
        "fr": "Français",
        "bn": "বাংলা",
        "pt": "Português",
        "id": "Bahasa Indonesia",
        "ur": "اردو",
    }
    SUPPORTED_LANGUAGES = tuple(LANGUAGE_LABELS)
    RTL_LANGUAGES = frozenset({"ar", "ur"})
    _LEGACY_LOCALES = {
        "English": "en",
        "हिन्दी (Hindi)": "hi",
        "हिन्दी": "hi",
        "日本語": "ja",
        "日本語 (Japanese)": "ja",
        "한국어 (Korean)": "ko",
        "한국어": "ko",
        "简体中文 (Mandarin Chinese)": "zh-Hans",
        "Español (Spanish)": "es",
        "Español": "es",
        "العربية (العربية الفصحى)": "ar",
        "العربية": "ar",
        "Français (French)": "fr",
        "Français": "fr",
        "বাংলা (Bengali)": "bn",
        "বাংলা": "bn",
        "Português (Portuguese)": "pt",
        "Português": "pt",
        "Bahasa Indonesia": "id",
        "اردو (Urdu)": "ur",
        "اردو": "ur",
    }

    _LOCALES = {
        "en": {
            "app": "AnimeVault",
            "settings": "Settings",
            "save": "Save",
            "cancel": "Cancel",
            "delete": "Delete",
            "confirm": "Confirm",
            "ok": "OK",
            "apply": "Apply",
            "restore": "Restore",
            "search": "Search",
            "theme": "Theme",
            "accent": "Accent colour",
            "glass": "Glass intensity",
            "animations": "Animations",
            "reduce": "Reduce effects",
            "library": "Library",
            "view": "Default view",
            "progress": "Show progress",
            "delete_confirm": "Confirm before deleting",
            "auto_complete": "Auto complete",
            "notifications": "Notifications",
            "new_episode": "New episode alerts",
            "release_reminder": "Release reminders",
            "reminder_lead": "Reminder lead time",
            "badge": "App icon badge count",
            "data": "Data & Storage",
            "auto_backup": "Automatic backups",
            "backup_freq": "Backup frequency",
            "backups_to_keep": "Backups to keep",
            "back_up_now": "Back up now",
            "clear_cache": "Clear cache",
            "metadata": "Metadata",
            "source": "Metadata source",
            "fetch_on_start": "Fetch missing data on startup",
            "overwrite": "Overwrite existing fields",
            "auto_retry": "Retry failed lookups",
            "recommendations": "Recommendations",
            "basis": "Base suggestions on",
            "num_suggestions": "Number of suggestions",
            "hide_planned": "Hide Plan to Watch",
            "adult": "Include adult titles",
            "performance": "Performance",
            "hardware_accel": "Hardware acceleration",
            "cache_size": "Image cache size",
            "lazy_load": "Lazy-load posters",
            "virtual_list": "Virtualize long lists",
            "language": "Language",
            "app_language": "App language",
            "title_language": "Anime title language",
            "date_format": "Date format",
            "about": "About",
            "version": "Version",
            "check_updates": "Check for Updates",
            "licenses": "Open source licenses",
            "restart_required": "Restart required to take effect",
            "apply_success": "Settings applied successfully",
        },
        "ja": {
            "app": "AnimeVault",
            "settings": "設定",
            "save": "保存",
            "cancel": "キャンセル",
            "delete": "削除",
            "confirm": "確認",
            "ok": "OK",
            "apply": "適用",
            "restore": "デフォルトに戻す",
            "search": "検索",
            "theme": "テーマ",
            "accent": "アクセント色",
            "glass": "ガラス濃度",
            "animations": "アニメーション",
            "reduce": "効果を減らす",
            "library": "ライブラリ",
            "view": "デフォルト表示",
            "progress": "進捗を表示",
            "delete_confirm": "削除前に確認",
            "auto_complete": "自動完了",
            "notifications": "通知",
            "new_episode": "新エピソード通知",
            "release_reminder": "発売リマインダー",
            "reminder_lead": "リマインダー時間",
            "badge": "アプリアイコンにバッジを表示",
            "data": "データと保存",
            "auto_backup": "自動バックアップ",
            "backup_freq": "バックアップ頻度",
            "backups_to_keep": "保持するバックアップ数",
            "back_up_now": "今すぐバックアップ",
            "clear_cache": "キャッシュをクリア",
            "metadata": "メタデータ",
            "source": "メタデータソース",
            "fetch_on_start": "起動時にデータを取得",
            "overwrite": "既存フィールドを上書き",
            "auto_retry": "失敗した検索を自動再試行",
            "recommendations": "おすすめ",
            "basis": "推薦の基準",
            "num_suggestions": "おすすめ数",
            "hide_planned": "計画中の作品を隠す",
            "adult": "成人向け作品を含める",
            "performance": "パフォーマンス",
            "hardware_accel": "ハードウェアアクセラレーション",
            "cache_size": "画像キャッシュサイズ",
            "lazy_load": "ポスターを遅延読み込み",
            "virtual_list": "長いリストを仮想化",
            "language": "言語",
            "app_language": "アプリ言語",
            "title_language": "作品タイトルの言語",
            "date_format": "日付形式",
            "about": "について",
            "version": "バージョン",
            "check_updates": "更新を確認",
            "licenses": "オープンソースライセンス",
            "restart_required": "再起動が必要です",
            "apply_success": "設定を適用しました",
        },
    }

    _UI_LOCALES = {
        "ja": {
            "AnimeVault": "AnimeVault",
            "YOUR COLLECTION": "あなたのコレクション",
            "Library": "ライブラリ",
            "Dashboard": "ダッシュボード",
            "titles": "作品",
            "ordered and filtered by AnimeVault": "AnimeVaultで並べ替え・絞り込み",
            "Selecting": "選択中",
            "Select": "選択",
            "Loading library…": "ライブラリを読み込み中…",
            "No titles match the current library filters.": "現在のライブラリ条件に一致する作品はありません。",
            "More options": "その他の操作",
            "Progress": "進捗",
            "Favorite": "お気に入り",
            "Personal": "個人情報",
            "Metadata": "メタデータ",
            "Provider IDs": "プロバイダーID",
            "Tier": "評価ランク",
            "Status": "ステータス",
            "Rereads": "再読回数",
            "Rewatches": "再視聴回数",
            "Yes": "はい",
            "No": "いいえ",
            "Episodes": "話数",
            "Chapters": "章数",
            "Volumes": "巻数",
            "Duration": "再生時間",
            "Season": "シーズン",
            "Year": "年",
            "Aired / Published": "放送・刊行日",
            "Genres": "ジャンル",
            "Authors": "作者",
            "Studios": "制作会社",
            "Serialization": "掲載誌",
            "AniList": "AniList",
            "MAL / Jikan": "MAL / Jikan",
            "Source": "ソース",
            "Fetched": "取得日",
            "Close": "閉じる",
            "Planned": "予定",
            "Plan to Watch": "視聴予定",
            "Plan to Read": "読書予定",
            "Watching": "視聴中",
            "Reading": "読書中",
            "Rewatching": "再視聴中",
            "Rereading": "再読中",
            "Completed": "完了",
            "On Hold": "保留",
            "Dropped": "中断",
            "Unknown": "不明",
            "anime": "アニメ",
            "manga": "漫画",
            "manhwa": "韓国漫画",
            "manhua": "中国漫画",
            "Loading dashboard from the AnimeVault database…": "AnimeVaultのデータベースから分析を読み込み中…",
            "Dashboard unavailable": "ダッシュボードを利用できません",
            "Retry": "再試行",
            "Library Dashboard": "ライブラリダッシュボード",
            "Collection metrics and recorded progress activity": "コレクションの統計と記録された進捗",
            "Updated": "更新日時",
            "Back to Library": "ライブラリに戻る",
            "Refresh": "更新",
            "Your library is empty for the selected filters.": "選択した条件に一致する作品はありません。",
            "Whole library": "ライブラリ全体",
            "Personal activity": "個人の利用履歴",
            "Total items": "作品数",
            "Completed items": "完了した作品",
            "In progress": "進行中",
            "Favorites": "お気に入り",
            "Avg Anime score": "アニメ平均評価",
            "Rated Anime": "評価済みアニメ",
            "Tiered items": "ランク評価済み",
            "Unique genres": "ジャンル数",
            "Media": "メディア",
            "All media": "すべてのメディア",
            "All statuses": "すべてのステータス",
            "All formats": "すべての形式",
            "All genres": "すべてのジャンル",
            "Recorded dates": "記録日",
            "All dates": "すべての期間",
            "Last 30 days": "過去30日",
            "Last 90 days": "過去90日",
            "Last year": "過去1年",
            "Media distribution": "メディア別の作品数",
            "Share of the selected collection by media category.": "選択したコレクションのメディア別内訳。",
            "Format proportions": "形式の内訳",
            "Format mix from saved anime media types and literature formats.": "保存されたアニメの種類と漫画の形式。",
            "Genre bubble map": "ジャンル分布",
            "Bubble size is the number of matching records; colour is the media type most often tagged.": "円の大きさは該当作品数、色は最も多いメディア種別を示します。",
            "Status breakdown": "ステータス別の作品数",
            "Statuses are independent states, not sequential stages.": "ステータスは独立した状態で、連続する段階ではありません。",
            "Most common genres": "よくあるジャンル",
            "Distinct genre tags on matching library records.": "該当作品に登録された重複のないジャンル。",
            "Status by media type": "メディア別ステータス",
            "Each bar splits one media category by status.": "各棒はメディア種別ごとのステータス内訳です。",
            "Tier distribution": "ランクの分布",
            "Saved personal tiers; unranked items are not counted.": "保存された個人ランク。未評価は含みません。",
            "Release years": "公開・刊行年",
            "Anime season year, aired date and literature start dates when available.": "利用可能なアニメのシーズン年・放送日、漫画の連載開始日。",
            "Recorded personal dates by month": "記録された日付（月別）",
            "Uses saved first/last progress and completion dates; no history is inferred.": "保存された開始・最終進捗・完了日のみを使用します。履歴は推測しません。",
            "Recorded-date heat map": "記録日のヒートマップ",
            "Saved personal progress dates grouped by year and month.": "保存された個人の進捗日を年・月別に表示します。",
            "Recent recorded activity": "最近の記録",
            "No recorded activity matches these filters.": "条件に一致する履歴はありません。",
            "Recorded items": "履歴のある作品",
            "Recorded events": "記録された日付",
            "Start dates": "開始日",
            "Last progress dates": "最終進捗日",
            "Completion dates": "完了日",
            "Current in-progress items": "現在進行中の作品",
            "Recommendations": "おすすめ",
            "Generated by the existing recommendation workflow.": "既存のおすすめ機能で生成されます。",
            "Open Recommendations": "おすすめを開く",
            "No matching values": "該当するデータはありません",
            "Values come from saved AnimeVault records.": "AnimeVaultに保存されたデータを使用しています。",
            "Settings": "設定",
            "Cancel": "キャンセル",
            "Save": "保存",
            "Genre": "ジャンル",
            "Format": "形式",
            "Nothing recorded for these filters.": "選択した条件に該当する記録はありません。",
            "Search settings": "設定を検索",
            "Search results": "検索結果",
            "No settings match “{query}”. Try a shorter word.": "「{query}」に一致する設定はありません。短い語句をお試しください。",
            "Appearance & Personalization": "外観とカスタマイズ",
            "Changes preview here instantly. Press Apply to keep them.": "変更はすぐにプレビューされます。適用を押すと保存されます。",
            "Colour Palette": "カラーパレット",
            "Popular palettes": "人気のパレット",
            " · you are using an unsaved custom palette": " · 未保存のカスタムパレットを使用中",
            "Accent colour": "アクセントカラー",
            "Used for highlights, toggles and the active tab.": "ハイライト、切り替え、選択中のタブに使用します。",
            "Colour studio": "カラースタジオ",
            "Pick or mix any colour for the accent, background, surface or text.": "アクセント、背景、パネル、文字の色を選択・調整します。",
            "Interface effects": "インターフェース効果",
            "Glass intensity": "ガラス効果の強さ",
            "Blur and transparency of panels": "パネルのぼかしと透明度",
            "Animations": "アニメーション",
            "Bubbles, wobble and motion": "泡、揺れ、動き",
            "Reduce effects": "効果を減らす",
            "Flat panels with no blur, for older machines": "ぼかしを使わない表示。古いPC向け。",
            "Restore Defaults": "初期設定に戻す",
            "Settings applied": "設定を適用しました",
            "Unsaved changes": "未保存の変更",
            "Apply": "適用",
            "Grid": "グリッド",
            "List": "リスト",
            "Compact": "コンパクト",
            "Show progress on cards": "カードに進捗を表示",
            "Confirm before deleting": "削除前に確認",
            "Ask first when removing titles": "作品を削除する前に確認します",
            "Move finished titles to Completed": "完了した作品を完了済みに移動",
            "New episode alerts": "新エピソード通知",
            "Release reminders": "配信・発売リマインダー",
            "Remind me": "通知のタイミング",
            "1 hour before": "1時間前",
            "1 day before": "1日前",
            "1 week before": "1週間前",
            "Show badge count on the app icon": "アプリアイコンに件数を表示",
            "Automatic backups": "自動バックアップ",
            "Save a copy of your database on a schedule": "スケジュールに従ってデータベースを保存します",
            "Backup frequency": "バックアップ頻度",
            "Daily": "毎日",
            "Weekly": "毎週",
            "Monthly": "毎月",
            "Backups to keep": "保持するバックアップ数",
            "Back up now": "今すぐバックアップ",
            "Create a backup right away": "すぐにバックアップを作成します",
            "Back Up Database": "データベースをバックアップ",
            "Image cache": "画像キャッシュ",
            "Remove downloaded posters": "ダウンロード済みポスターを削除します",
            "Clear Cache": "キャッシュを削除",
            "Metadata source": "メタデータの取得元",
            "Fetch missing data on startup": "起動時に不足データを取得",
            "Overwrite existing fields": "既存の項目を上書き",
            "Replace values you already have": "入力済みの値を置き換えます",
            "Retry failed lookups automatically": "失敗した検索を自動で再試行",
            "Base suggestions on": "おすすめの基準",
            "Number of suggestions": "おすすめの件数",
            "Hide titles already in Plan to Watch": "視聴予定にある作品を隠す",
            "Include adult titles": "成人向け作品を含める",
            "Hardware acceleration": "ハードウェアアクセラレーション",
            "Restart required to take effect": "反映には再起動が必要です",
            "Image cache size": "画像キャッシュ容量",
            "Load posters as you scroll": "スクロール時にポスターを読み込む",
            "Virtualize long lists": "長いリストを仮想化",
            "App language": "アプリの言語",
            "Title language": "作品タイトルの言語",
            "Date format": "日付形式",
            "Version": "バージョン",
            "Updates": "更新",
            "See if a newer version is available": "新しいバージョンを確認します",
            "Check for Updates": "更新を確認",
            "Open source licenses": "オープンソースライセンス",
            "View Licenses": "ライセンスを表示",
            "Hue": "色相",
            "Pick from screen": "画面から色を選択",
            "Palette name": "パレット名",
            "Custom accent colour": "カスタムアクセントカラー",
            "Search": "検索",
            "Language": "言語",
            "About": "このアプリについて",
            "Appearance": "外観",
            "Data & Storage": "データとストレージ",
            "Notifications": "通知",
            "Performance": "パフォーマンス",
            "Anime": "アニメ",
            "Manga": "漫画",
            "Manhwa": "韓国漫画",
            "Manhua": "中国漫画",
            "Started": "開始",
            "Last progress": "最終進捗",
            "unknown": "不明",
            "episodes": "話",
            "chapters": "章",
            "min": "分",
            "accent": "アクセント",
            "Custom": "カスタム",
            "Colour to edit": "編集する色",
            "Value": "値",
            "Hex colour": "16進数カラー",
            "Harmony": "配色",
            "Shades": "濃淡",
            "Build palette from accent": "アクセントからパレットを作成",
            "Save palette": "パレットを保存",
            "Close settings": "設定を閉じる",
            "Settings bridge is unavailable; changes were not saved.": "設定ブリッジを利用できないため、変更は保存されませんでした。",
            "Settings could not be saved.": "設定を保存できませんでした。",
            "Analogous -30°": "類似色 -30°",
            "Analogous +30°": "類似色 +30°",
            "Triad 120°": "三色配色 120°",
            "Triad 240°": "三色配色 240°",
            "Complement": "補色",
            "Darkest": "最も暗い",
            "Darker": "暗い",
            "Base": "基本",
            "Lighter": "明るい",
            "Lightest": "最も明るい",
            "Purple": "紫",
            "Blue": "青",
            "Pink": "ピンク",
            "Mint": "ミント",
            "Amber": "琥珀色",
            "Settings bridge is unavailable": "設定ブリッジを利用できません",
            "Media, status, format and genre filters apply to both sections. Recorded-date filters affect personal activity only.": "メディア、ステータス、形式、ジャンルの条件は両方に適用されます。記録日の条件は個人の履歴のみに適用されます。",
            "Help": "ヘルプ",
            "⇧ Upload": "⇧ インポート",
            "⤓ Export": "⤓ エクスポート",
            "▤ Delete": "▤ 削除",
            "✓ Select": "✓ 選択",
            "✓ Selecting": "✓ 選択中",
            "⟳ Fetch Missing Data": "⟳ 不足データを取得",
            "↻ Retry Failed": "↻ 失敗分を再試行",
            "Refresh All Data": "すべてのデータを更新",
            "README": "README",
            "Delete Selected": "選択項目を削除",
            "Toggle Selection Mode": "選択モードを切り替え",
            "Accent": "アクセント",
            "Secondary": "セカンダリ",
            "Background": "背景",
            "Surface": "パネル",
            "Text": "テキスト",
            "Saturation and brightness": "彩度と明るさ",
            "Add Selected": "選択項目を追加",
            "Successfully added": "追加成功",
            "Already existed / skipped": "既存のためスキップ",
            "Failed": "失敗",
            "Enter just a title — AnimeVault finds everything else.": "タイトルを入力するだけで、AnimeVaultが情報を検索します。",
            "Search failed": "検索に失敗しました",
            "result(s)": "件の結果",
            "No results found.": "結果が見つかりません。",
            "Could not save": "保存できませんでした",
            "Batch addition complete": "一括追加完了",
            "Missing title": "タイトルがありません",
            "Please enter a title.": "タイトルを入力してください。",
            "Waiting for the active search to finish safely...": "検索処理の安全な終了を待っています…",
            "Finishing the active search safely...": "検索処理を安全に終了しています…",
            "Dashboard response is incomplete.": "ダッシュボードの応答が不完全です。",
            "The AnimeVault Python bridge is unavailable.": "AnimeVaultのPythonブリッジを利用できません。",
            "Include entries marked private": "非公開に設定した作品を含める",
            "Private entries normally stay on this machine only. Tick this to upload them too.": "非公開の作品は通常このPCにのみ保存されます。選択するとアップロードされます。",
            "Upload Library": "ライブラリをアップロード",
            "Download Library": "ライブラリをダウンロード",
            "Disconnect Account": "アカウントを切断",
            "Cloud sync is not set up on this build.": "このビルドではクラウド同期が設定されていません。",
            "Not connected.": "未接続です。",
            "Connect a Google account to keep your library available on every machine. This is optional — AnimeVault works fully offline without it.": "Googleアカウントを接続すると、どのPCからでもライブラリを利用できます。任意機能です。AnimeVaultはオフラインでも利用できます。",
            "Cloud Sync failed": "クラウド同期に失敗しました",
            "Tools": "ツール",
            "Fetch Missing Data": "不足データを取得",
            "Refresh Anime Data": "アニメデータを更新",
            "Cloud Sync…": "クラウド同期…",
            "🎯 Recommendations": "🎯 おすすめ",
            "Open the recommendations panel": "おすすめパネルを開きます",
            "About AnimeVault": "AnimeVaultについて",
            "Documentation (README)": "ドキュメント（README）",
            "Developer Profile": "開発者プロフィール",
            "⇧  Upload": "⇧  インポート",
            "Import Excel (.xlsx)…": "Excelをインポート（.xlsx）…",
            "Import CSV (.csv)…": "CSVをインポート（.csv）…",
            "Import SQL Dump (.sql)…": "SQLダンプをインポート（.sql）…",
            "⤓  Export": "⤓  エクスポート",
            "Export to CSV…": "CSVにエクスポート…",
            "Export to Excel (.xlsx)…": "Excelにエクスポート（.xlsx）…",
            "Export to OpenDocument (.ods)…": "OpenDocumentにエクスポート（.ods）…",
            "Export to SQL Dump…": "SQLダンプにエクスポート…",
            "🗑  Delete": "🗑  削除",
            "✓  Select": "✓  選択",
            "✓  Selecting": "✓  選択中",
            "⟳  Fetch Missing Data": "⟳  不足データを取得",
            "↻  Retry Failed": "↻  失敗分を再試行",
            "View Details": "詳細を表示",
            "Edit": "編集",
            "Fetch / Refresh Metadata": "メタデータを取得・更新",
            "Delete": "削除",
            "More actions": "その他の操作",
            "Add": "追加",
            "Required": "必須",
            "Title *:": "タイトル *:",
            "Category:": "カテゴリ:",
            "Chapters:": "章数:",
            "Chapters read:": "読了した章数:",
            "Volumes:": "巻数:",
            "Episodes:": "話数:",
            "Episodes watched:": "視聴した話数:",
            "Status:": "ステータス:",
            "Tier:": "ランク:",
            "Personal notes…": "個人メモ…",
            "Notes:": "メモ:",
            "Manual Entry": "手動入力",
            "Searching…": "検索中…",
        }
    }

    _CORE_UI_LOCALES = {
        "hi": {
            "Settings": "सेटिंग्स", "Library": "लाइब्रेरी", "Dashboard": "डैशबोर्ड",
            "Anime": "एनीमे", "Manga": "मंगा", "Manhwa": "मनह्वा", "Manhua": "मन्हुआ",
            "Apply": "लागू करें", "Cancel": "रद्द करें", "Save": "सहेजें", "Delete": "हटाएँ",
            "Search": "खोजें", "App language": "ऐप की भाषा", "Title language": "शीर्षक की भाषा",
            "Date format": "दिनांक प्रारूप", "Whole library": "पूरी लाइब्रेरी",
            "Personal activity": "व्यक्तिगत गतिविधि", "Total items": "कुल शीर्षक",
            "Completed items": "पूर्ण शीर्षक", "In progress": "जारी",
            "Favorites": "पसंदीदा", "Recorded items": "गतिविधि वाले शीर्षक",
            "Recorded events": "दर्ज गतिविधियाँ", "Start dates": "शुरुआत की तारीखें",
            "Last progress dates": "अंतिम प्रगति की तारीखें", "Completion dates": "पूर्णता की तारीखें",
            "Watching": "देख रहे हैं", "Reading": "पढ़ रहे हैं", "Completed": "पूर्ण",
            "Plan to Watch": "देखने की योजना", "Plan to Read": "पढ़ने की योजना",
            "On Hold": "रोक पर", "Dropped": "छोड़ा गया", "Refresh": "रीफ़्रेश करें",
            "Retry": "फिर कोशिश करें", "All dates": "सभी तारीखें", "All media": "सभी मीडिया",
            "All statuses": "सभी स्थितियाँ", "All formats": "सभी प्रारूप",
            "All genres": "सभी शैलियाँ", "Genre": "शैली", "Status": "स्थिति",
            "Format": "प्रारूप", "Media": "मीडिया", "Episodes": "एपिसोड",
            "Chapters": "अध्याय", "Nothing recorded for these filters.": "इन फ़िल्टरों के लिए कोई गतिविधि दर्ज नहीं है।",
        },
        "ja": {
            "Total titles": "作品数", "Most common genres": "よくあるジャンル",
        },
        "ko": {
            "Settings": "설정", "Library": "라이브러리", "Dashboard": "대시보드",
            "Anime": "애니메이션", "Manga": "만화", "Manhwa": "웹툰", "Manhua": "중국 만화",
            "Apply": "적용", "Cancel": "취소", "Save": "저장", "Delete": "삭제",
            "Search": "검색", "App language": "앱 언어", "Title language": "제목 언어",
            "Date format": "날짜 형식", "Whole library": "전체 라이브러리",
            "Personal activity": "개인 활동", "Total items": "전체 작품",
            "Completed items": "완료한 작품", "In progress": "진행 중",
            "Favorites": "즐겨찾기", "Recorded items": "활동이 기록된 작품",
            "Recorded events": "기록된 활동", "Start dates": "시작 날짜",
            "Last progress dates": "최근 진행 날짜", "Completion dates": "완료 날짜",
            "Watching": "시청 중", "Reading": "읽는 중", "Completed": "완료",
            "Plan to Watch": "시청 예정", "Plan to Read": "읽을 예정",
            "On Hold": "보류", "Dropped": "중단", "Refresh": "새로고침",
            "Retry": "다시 시도", "All dates": "전체 날짜", "All media": "전체 미디어",
            "All statuses": "전체 상태", "All formats": "전체 형식",
            "All genres": "전체 장르", "Genre": "장르", "Status": "상태",
            "Format": "형식", "Media": "미디어", "Episodes": "에피소드",
            "Chapters": "챕터", "Nothing recorded for these filters.": "선택한 필터에 기록된 활동이 없습니다.",
        },
        "zh-Hans": {
            "Settings": "设置", "Library": "收藏库", "Dashboard": "仪表盘",
            "Anime": "动画", "Manga": "漫画", "Manhwa": "韩漫", "Manhua": "国漫",
            "Apply": "应用", "Cancel": "取消", "Save": "保存", "Delete": "删除",
            "Search": "搜索", "App language": "应用语言", "Title language": "作品标题语言",
            "Date format": "日期格式", "Whole library": "全部收藏",
            "Personal activity": "个人活动", "Total items": "作品总数",
            "Completed items": "已完成作品", "In progress": "进行中",
            "Favorites": "收藏", "Recorded items": "有活动记录的作品",
            "Recorded events": "记录的活动", "Start dates": "开始日期",
            "Last progress dates": "最近进度日期", "Completion dates": "完成日期",
            "Watching": "观看中", "Reading": "阅读中", "Completed": "已完成",
            "Plan to Watch": "待观看", "Plan to Read": "待阅读",
            "On Hold": "搁置", "Dropped": "已弃", "Refresh": "刷新",
            "Retry": "重试", "All dates": "所有日期", "All media": "所有媒体",
            "All statuses": "所有状态", "All formats": "所有格式",
            "All genres": "所有类型", "Genre": "类型", "Status": "状态",
            "Format": "格式", "Media": "媒体", "Episodes": "集数",
            "Chapters": "章节", "Nothing recorded for these filters.": "这些筛选条件下没有活动记录。",
        },
        "es": {
            "Settings": "Ajustes", "Library": "Biblioteca", "Dashboard": "Panel",
            "Anime": "Anime", "Manga": "Manga", "Manhwa": "Manhwa", "Manhua": "Manhua",
            "Apply": "Aplicar", "Cancel": "Cancelar", "Save": "Guardar", "Delete": "Eliminar",
            "Search": "Buscar", "App language": "Idioma de la aplicación", "Title language": "Idioma de los títulos",
            "Date format": "Formato de fecha", "Whole library": "Toda la biblioteca",
            "Personal activity": "Actividad personal", "Total items": "Títulos totales",
            "Completed items": "Títulos completados", "In progress": "En curso",
            "Favorites": "Favoritos", "Recorded items": "Títulos con actividad registrada",
            "Recorded events": "Eventos registrados", "Start dates": "Fechas de inicio",
            "Last progress dates": "Fechas del último progreso", "Completion dates": "Fechas de finalización",
            "Watching": "Viendo", "Reading": "Leyendo", "Completed": "Completado",
            "Plan to Watch": "Pendiente de ver", "Plan to Read": "Pendiente de leer",
            "On Hold": "En pausa", "Dropped": "Abandonado", "Refresh": "Actualizar",
            "Retry": "Reintentar", "All dates": "Todas las fechas", "All media": "Todos los medios",
            "All statuses": "Todos los estados", "All formats": "Todos los formatos",
            "All genres": "Todos los géneros", "Genre": "Género", "Status": "Estado",
            "Format": "Formato", "Media": "Medio", "Episodes": "Episodios",
            "Chapters": "Capítulos", "Nothing recorded for these filters.": "No hay actividad registrada para estos filtros.",
        },
        "ar": {
            "Settings": "الإعدادات", "Library": "المكتبة", "Dashboard": "لوحة المعلومات",
            "Anime": "أنمي", "Manga": "مانغا", "Manhwa": "مانهوا كورية", "Manhua": "مانهوا صينية",
            "Apply": "تطبيق", "Cancel": "إلغاء", "Save": "حفظ", "Delete": "حذف",
            "Search": "بحث", "App language": "لغة التطبيق", "Title language": "لغة العناوين",
            "Date format": "تنسيق التاريخ", "Whole library": "المكتبة بالكامل",
            "Personal activity": "النشاط الشخصي", "Total items": "إجمالي العناوين",
            "Completed items": "العناوين المكتملة", "In progress": "قيد المتابعة",
            "Favorites": "المفضلة", "Recorded items": "عناوين لها نشاط مسجل",
            "Recorded events": "الأنشطة المسجلة", "Start dates": "تواريخ البدء",
            "Last progress dates": "تواريخ آخر تقدم", "Completion dates": "تواريخ الإكمال",
            "Watching": "قيد المشاهدة", "Reading": "قيد القراءة", "Completed": "مكتمل",
            "Plan to Watch": "مخطط للمشاهدة", "Plan to Read": "مخطط للقراءة",
            "On Hold": "معلق", "Dropped": "متروك", "Refresh": "تحديث",
            "Retry": "إعادة المحاولة", "All dates": "كل التواريخ", "All media": "كل الوسائط",
            "All statuses": "كل الحالات", "All formats": "كل التنسيقات",
            "All genres": "كل الأنواع", "Genre": "النوع", "Status": "الحالة",
            "Format": "التنسيق", "Media": "الوسيط", "Episodes": "الحلقات",
            "Chapters": "الفصول", "Nothing recorded for these filters.": "لا يوجد نشاط مسجل لهذه المرشحات.",
        },
        "fr": {
            "Settings": "Paramètres", "Library": "Bibliothèque", "Dashboard": "Tableau de bord",
            "Anime": "Anime", "Manga": "Manga", "Manhwa": "Manhwa", "Manhua": "Manhua",
            "Apply": "Appliquer", "Cancel": "Annuler", "Save": "Enregistrer", "Delete": "Supprimer",
            "Search": "Rechercher", "App language": "Langue de l’application", "Title language": "Langue des titres",
            "Date format": "Format de date", "Whole library": "Toute la bibliothèque",
            "Personal activity": "Activité personnelle", "Total items": "Nombre total de titres",
            "Completed items": "Titres terminés", "In progress": "En cours",
            "Favorites": "Favoris", "Recorded items": "Titres avec activité enregistrée",
            "Recorded events": "Événements enregistrés", "Start dates": "Dates de début",
            "Last progress dates": "Dates du dernier progrès", "Completion dates": "Dates de fin",
            "Watching": "En visionnage", "Reading": "En lecture", "Completed": "Terminé",
            "Plan to Watch": "À regarder", "Plan to Read": "À lire",
            "On Hold": "En pause", "Dropped": "Abandonné", "Refresh": "Actualiser",
            "Retry": "Réessayer", "All dates": "Toutes les dates", "All media": "Tous les médias",
            "All statuses": "Tous les statuts", "All formats": "Tous les formats",
            "All genres": "Tous les genres", "Genre": "Genre", "Status": "Statut",
            "Format": "Format", "Media": "Média", "Episodes": "Épisodes",
            "Chapters": "Chapitres", "Nothing recorded for these filters.": "Aucune activité enregistrée pour ces filtres.",
        },
        "bn": {
            "Settings": "সেটিংস", "Library": "লাইব্রেরি", "Dashboard": "ড্যাশবোর্ড",
            "Anime": "অ্যানিমে", "Manga": "মাঙ্গা", "Manhwa": "মানহওয়া", "Manhua": "মানহুয়া",
            "Apply": "প্রয়োগ করুন", "Cancel": "বাতিল", "Save": "সংরক্ষণ করুন", "Delete": "মুছুন",
            "Search": "খুঁজুন", "App language": "অ্যাপের ভাষা", "Title language": "শিরোনামের ভাষা",
            "Date format": "তারিখের বিন্যাস", "Whole library": "সম্পূর্ণ লাইব্রেরি",
            "Personal activity": "ব্যক্তিগত কার্যকলাপ", "Total items": "মোট শিরোনাম",
            "Completed items": "সম্পন্ন শিরোনাম", "In progress": "চলমান",
            "Favorites": "পছন্দের", "Recorded items": "কার্যকলাপ নথিভুক্ত শিরোনাম",
            "Recorded events": "নথিভুক্ত কার্যকলাপ", "Start dates": "শুরুর তারিখ",
            "Last progress dates": "সর্বশেষ অগ্রগতির তারিখ", "Completion dates": "সম্পন্নের তারিখ",
            "Watching": "দেখা হচ্ছে", "Reading": "পড়া হচ্ছে", "Completed": "সম্পন্ন",
            "Plan to Watch": "দেখার পরিকল্পনা", "Plan to Read": "পড়ার পরিকল্পনা",
            "On Hold": "স্থগিত", "Dropped": "বাদ দেওয়া", "Refresh": "রিফ্রেশ",
            "Retry": "আবার চেষ্টা করুন", "All dates": "সব তারিখ", "All media": "সব মাধ্যম",
            "All statuses": "সব অবস্থা", "All formats": "সব বিন্যাস",
            "All genres": "সব ধরন", "Genre": "ধরন", "Status": "অবস্থা",
            "Format": "বিন্যাস", "Media": "মাধ্যম", "Episodes": "পর্ব",
            "Chapters": "অধ্যায়", "Nothing recorded for these filters.": "এই ফিল্টারগুলোর জন্য কোনো কার্যকলাপ নথিভুক্ত নেই।",
        },
        "pt": {
            "Settings": "Configurações", "Library": "Biblioteca", "Dashboard": "Painel",
            "Anime": "Anime", "Manga": "Mangá", "Manhwa": "Manhwa", "Manhua": "Manhua",
            "Apply": "Aplicar", "Cancel": "Cancelar", "Save": "Salvar", "Delete": "Excluir",
            "Search": "Pesquisar", "App language": "Idioma do aplicativo", "Title language": "Idioma dos títulos",
            "Date format": "Formato de data", "Whole library": "Biblioteca completa",
            "Personal activity": "Atividade pessoal", "Total items": "Total de títulos",
            "Completed items": "Títulos concluídos", "In progress": "Em andamento",
            "Favorites": "Favoritos", "Recorded items": "Títulos com atividade registrada",
            "Recorded events": "Eventos registrados", "Start dates": "Datas de início",
            "Last progress dates": "Datas do último progresso", "Completion dates": "Datas de conclusão",
            "Watching": "Assistindo", "Reading": "Lendo", "Completed": "Concluído",
            "Plan to Watch": "Planejado para assistir", "Plan to Read": "Planejado para ler",
            "On Hold": "Em espera", "Dropped": "Abandonado", "Refresh": "Atualizar",
            "Retry": "Tentar novamente", "All dates": "Todas as datas", "All media": "Todas as mídias",
            "All statuses": "Todos os status", "All formats": "Todos os formatos",
            "All genres": "Todos os gêneros", "Genre": "Gênero", "Status": "Status",
            "Format": "Formato", "Media": "Mídia", "Episodes": "Episódios",
            "Chapters": "Capítulos", "Nothing recorded for these filters.": "Nenhuma atividade registrada para estes filtros.",
        },
        "id": {
            "Settings": "Pengaturan", "Library": "Koleksi", "Dashboard": "Dasbor",
            "Anime": "Anime", "Manga": "Manga", "Manhwa": "Manhwa", "Manhua": "Manhua",
            "Apply": "Terapkan", "Cancel": "Batal", "Save": "Simpan", "Delete": "Hapus",
            "Search": "Cari", "App language": "Bahasa aplikasi", "Title language": "Bahasa judul",
            "Date format": "Format tanggal", "Whole library": "Seluruh koleksi",
            "Personal activity": "Aktivitas pribadi", "Total items": "Jumlah judul",
            "Completed items": "Judul selesai", "In progress": "Sedang berlangsung",
            "Favorites": "Favorit", "Recorded items": "Judul dengan aktivitas tercatat",
            "Recorded events": "Aktivitas tercatat", "Start dates": "Tanggal mulai",
            "Last progress dates": "Tanggal progres terakhir", "Completion dates": "Tanggal selesai",
            "Watching": "Sedang menonton", "Reading": "Sedang membaca", "Completed": "Selesai",
            "Plan to Watch": "Rencana ditonton", "Plan to Read": "Rencana dibaca",
            "On Hold": "Ditunda", "Dropped": "Ditinggalkan", "Refresh": "Muat ulang",
            "Retry": "Coba lagi", "All dates": "Semua tanggal", "All media": "Semua media",
            "All statuses": "Semua status", "All formats": "Semua format",
            "All genres": "Semua genre", "Genre": "Genre", "Status": "Status",
            "Format": "Format", "Media": "Media", "Episodes": "Episode",
            "Chapters": "Bab", "Nothing recorded for these filters.": "Tidak ada aktivitas tercatat untuk filter ini.",
        },
        "ur": {
            "Settings": "ترتیبات", "Library": "لائبریری", "Dashboard": "ڈیش بورڈ",
            "Anime": "اینیمی", "Manga": "مانگا", "Manhwa": "مانہوا", "Manhua": "مانہوا",
            "Apply": "لاگو کریں", "Cancel": "منسوخ", "Save": "محفوظ کریں", "Delete": "حذف کریں",
            "Search": "تلاش", "App language": "ایپ کی زبان", "Title language": "عنوانات کی زبان",
            "Date format": "تاریخ کی ترتیب", "Whole library": "پوری لائبریری",
            "Personal activity": "ذاتی سرگرمی", "Total items": "کل عنوانات",
            "Completed items": "مکمل عنوانات", "In progress": "جاری",
            "Favorites": "پسندیدہ", "Recorded items": "سرگرمی والے عنوانات",
            "Recorded events": "درج شدہ سرگرمیاں", "Start dates": "آغاز کی تاریخیں",
            "Last progress dates": "آخری پیش رفت کی تاریخیں", "Completion dates": "تکمیل کی تاریخیں",
            "Watching": "دیکھ رہے ہیں", "Reading": "پڑھ رہے ہیں", "Completed": "مکمل",
            "Plan to Watch": "دیکھنے کا منصوبہ", "Plan to Read": "پڑھنے کا منصوبہ",
            "On Hold": "روکا گیا", "Dropped": "چھوڑ دیا گیا", "Refresh": "تازہ کریں",
            "Retry": "دوبارہ کوشش", "All dates": "تمام تاریخیں", "All media": "تمام میڈیا",
            "All statuses": "تمام حالتیں", "All formats": "تمام فارمیٹس",
            "All genres": "تمام اصناف", "Genre": "صنف", "Status": "حالت",
            "Format": "فارمیٹ", "Media": "میڈیا", "Episodes": "اقساط",
            "Chapters": "ابواب", "Nothing recorded for these filters.": "ان فلٹرز کے لیے کوئی سرگرمی درج نہیں۔",
        },
    }

    _DASHBOARD_DRAFT_KEYS = (
        "Dashboard unavailable",
        "Library Dashboard",
        "Updated",
        "Back to Library",
        "Media distribution",
        "Format proportions",
        "Genre bubble map",
        "Status breakdown",
        "Most common genres",
        "Status by media type",
        "Tier distribution",
        "Release years",
        "Recent recorded activity",
        "Titles started",
        "Titles completed",
        "Currently watching",
        "Currently reading",
        "Completion trends",
        "Open Recommendations",
        "Average progress",
        "Favorite titles",
        "Metadata completeness",
        "Rating distribution",
        "Unknown media",
        "All activity types",
        "Reset filters",
    )
    # Machine-generated drafts for review; missing catalog entries remain visible to the checker.
    _DASHBOARD_TRANSLATION_DRAFTS = {
        "ja": (
            "ダッシュボードを利用できません", "ライブラリダッシュボード", "更新日時", "ライブラリに戻る",
            "メディア別の分布", "形式の割合", "ジャンルのバブルマップ", "ステータスの内訳",
            "よくあるジャンル", "メディア別ステータス", "ランクの分布", "公開年・刊行年",
            "最近の記録", "開始した作品", "完了した作品", "視聴中", "読書中", "完了傾向",
            "おすすめを開く", "平均進捗", "お気に入り作品", "メタデータの充実度", "評価の分布",
            "不明なメディア", "すべてのアクティビティ種別", "フィルターをリセット",
        ),
        "hi": (
            "डैशबोर्ड उपलब्ध नहीं है", "लाइब्रेरी डैशबोर्ड", "अपडेट किया गया", "लाइब्रेरी पर वापस जाएँ",
            "मीडिया वितरण", "प्रारूप अनुपात", "शैली बबल मानचित्र", "स्थिति का विवरण",
            "सबसे सामान्य शैलियाँ", "मीडिया प्रकार के अनुसार स्थिति", "टियर वितरण", "रिलीज़ वर्ष",
            "हाल की दर्ज गतिविधि", "शुरू किए गए शीर्षक", "पूर्ण किए गए शीर्षक", "अभी देख रहे हैं",
            "अभी पढ़ रहे हैं", "पूर्णता के रुझान", "सिफ़ारिशें खोलें", "औसत प्रगति", "पसंदीदा शीर्षक",
            "मेटाडेटा पूर्णता", "रेटिंग वितरण", "अज्ञात मीडिया", "सभी गतिविधि प्रकार", "फ़िल्टर रीसेट करें",
        ),
        "ko": (
            "대시보드를 사용할 수 없습니다", "라이브러리 대시보드", "업데이트됨", "라이브러리로 돌아가기",
            "미디어 분포", "형식 비율", "장르 버블 맵", "상태 분석", "가장 많은 장르",
            "미디어 유형별 상태", "등급 분포", "공개 연도", "최근 기록된 활동", "시작한 작품",
            "완료한 작품", "현재 시청 중", "현재 읽는 중", "완료 추이", "추천 열기", "평균 진행률",
            "즐겨찾는 작품", "메타데이터 완성도", "평점 분포", "알 수 없는 미디어", "모든 활동 유형",
            "필터 초기화",
        ),
        "zh-Hans": (
            "仪表盘不可用", "收藏库仪表盘", "更新时间", "返回收藏库", "媒体分布", "格式比例",
            "类型气泡图", "状态明细", "常见类型", "按媒体类型查看状态", "等级分布", "发行年份",
            "最近记录的活动", "已开始作品", "已完成作品", "正在观看", "正在阅读", "完成趋势",
            "打开推荐", "平均进度", "收藏的作品", "元数据完整度", "评分分布", "未知媒体",
            "所有活动类型", "重置筛选条件",
        ),
        "es": (
            "Panel no disponible", "Panel de la biblioteca", "Actualizado", "Volver a la biblioteca",
            "Distribución por medio", "Proporción de formatos", "Mapa de burbujas de géneros",
            "Desglose por estado", "Géneros más frecuentes", "Estado por tipo de medio",
            "Distribución de niveles", "Años de publicación", "Actividad registrada reciente",
            "Títulos iniciados", "Títulos completados", "Viendo ahora", "Leyendo ahora",
            "Tendencias de finalización", "Abrir recomendaciones", "Progreso medio", "Títulos favoritos",
            "Completitud de metadatos", "Distribución de valoraciones", "Medio desconocido",
            "Todos los tipos de actividad", "Restablecer filtros",
        ),
        "ar": (
            "لوحة المعلومات غير متاحة", "لوحة المكتبة", "تم التحديث", "العودة إلى المكتبة",
            "توزيع الوسائط", "نسب التنسيقات", "خريطة فقاعات الأنواع", "تفصيل الحالات",
            "الأنواع الأكثر شيوعًا", "الحالة حسب نوع الوسيط", "توزيع المستويات", "سنوات الإصدار",
            "النشاط المسجل مؤخرًا", "العناوين التي بدأت", "العناوين المكتملة", "تتم مشاهدته الآن",
            "تتم قراءته الآن", "اتجاهات الإكمال", "فتح التوصيات", "متوسط التقدم", "العناوين المفضلة",
            "اكتمال البيانات الوصفية", "توزيع التقييمات", "وسائط غير معروفة", "كل أنواع النشاط",
            "إعادة ضبط عوامل التصفية",
        ),
        "fr": (
            "Tableau de bord indisponible", "Tableau de bord de la bibliothèque", "Mis à jour",
            "Retour à la bibliothèque", "Répartition des médias", "Proportions des formats",
            "Carte des genres en bulles", "Répartition des statuts", "Genres les plus fréquents",
            "Statut par type de média", "Répartition des niveaux", "Années de sortie",
            "Activité récente enregistrée", "Titres commencés", "Titres terminés", "En cours de visionnage",
            "En cours de lecture", "Tendances des fins", "Ouvrir les recommandations", "Progression moyenne",
            "Titres favoris", "Complétude des métadonnées", "Répartition des notes", "Média inconnu",
            "Tous les types d’activité", "Réinitialiser les filtres",
        ),
        "bn": (
            "ড্যাশবোর্ড উপলভ্য নয়", "লাইব্রেরি ড্যাশবোর্ড", "আপডেট করা হয়েছে", "লাইব্রেরিতে ফিরে যান",
            "মাধ্যমের বণ্টন", "ফরম্যাটের অনুপাত", "ধরনের বুদবুদ মানচিত্র", "অবস্থার বিবরণ",
            "সবচেয়ে সাধারণ ধরন", "মাধ্যমের ধরন অনুযায়ী অবস্থা", "স্তরের বণ্টন", "প্রকাশের বছর",
            "সাম্প্রতিক নথিভুক্ত কার্যকলাপ", "শুরু করা শিরোনাম", "সম্পন্ন শিরোনাম", "এখন দেখা হচ্ছে",
            "এখন পড়া হচ্ছে", "সম্পন্নের প্রবণতা", "সুপারিশ খুলুন", "গড় অগ্রগতি", "প্রিয় শিরোনাম",
            "মেটাডেটার সম্পূর্ণতা", "রেটিংয়ের বণ্টন", "অজানা মাধ্যম", "সব কার্যকলাপের ধরন",
            "ফিল্টার পুনরায় সেট করুন",
        ),
        "pt": (
            "Painel indisponível", "Painel da biblioteca", "Atualizado", "Voltar à biblioteca",
            "Distribuição por mídia", "Proporções de formatos", "Mapa de bolhas de gêneros",
            "Detalhamento de status", "Gêneros mais comuns", "Status por tipo de mídia",
            "Distribuição de níveis", "Anos de lançamento", "Atividade registrada recente",
            "Títulos iniciados", "Títulos concluídos", "Assistindo agora", "Lendo agora",
            "Tendências de conclusão", "Abrir recomendações", "Progresso médio", "Títulos favoritos",
            "Completude dos metadados", "Distribuição de avaliações", "Mídia desconhecida",
            "Todos os tipos de atividade", "Redefinir filtros",
        ),
        "id": (
            "Dasbor tidak tersedia", "Dasbor koleksi", "Diperbarui", "Kembali ke koleksi",
            "Distribusi media", "Proporsi format", "Peta gelembung genre", "Rincian status",
            "Genre paling umum", "Status menurut jenis media", "Distribusi tingkatan", "Tahun rilis",
            "Aktivitas tercatat terbaru", "Judul dimulai", "Judul selesai", "Sedang menonton",
            "Sedang membaca", "Tren penyelesaian", "Buka rekomendasi", "Progres rata-rata",
            "Judul favorit", "Kelengkapan metadata", "Distribusi penilaian", "Media tidak dikenal",
            "Semua jenis aktivitas", "Atur ulang filter",
        ),
        "ur": (
            "ڈیش بورڈ دستیاب نہیں", "لائبریری ڈیش بورڈ", "تازہ کاری", "لائبریری پر واپس جائیں",
            "میڈیا کی تقسیم", "فارمیٹس کا تناسب", "صنف کا ببل نقشہ", "حالت کی تفصیل",
            "سب سے عام اصناف", "میڈیا کی قسم کے لحاظ سے حالت", "درجہ بندی کی تقسیم", "ریلیز کے سال",
            "حالیہ درج شدہ سرگرمی", "شروع کیے گئے عنوانات", "مکمل کیے گئے عنوانات", "ابھی دیکھ رہے ہیں",
            "ابھی پڑھ رہے ہیں", "تکمیل کے رجحانات", "سفارشات کھولیں", "اوسط پیش رفت", "پسندیدہ عنوانات",
            "میٹا ڈیٹا کی تکمیل", "درجہ بندی کی تقسیم", "نامعلوم میڈیا", "تمام سرگرمی کی اقسام",
            "فلٹر دوبارہ ترتیب دیں",
        ),
    }
    _NATURAL_SEARCH_KEYS = (
        "Standard Search",
        "Natural Language Search",
        "Search by title or keyword…",
        "Ask about your library, e.g. completed fantasy anime rated above 8.",
        "Search",
        "Interpreted as",
        "Results: {count} titles",
        "Edit condition",
        "Remove condition",
        "Weekend viewing hours (0 = unset)",
        "Set a local weekend viewing-time budget.",
        "English query understanding is supported; other input languages are not parsed.",
        "Top result explanations",
        "Similarity",
        "Estimated",
        "Enter a query to search your library.",
        "Anime ratings must be between 0 and 10.",
        "Popularity data is not available in the local library.",
        "Season count is not stored in the library, so one-season queries cannot be verified.",
        "A general edit timestamp is not stored; use start, progress, completion, or status-change dates instead.",
        "Weekend feasibility is unknown until viewing hours are configured; results are ranked by remaining runtime.",
        "Insufficient shared metadata to rank results; genre overlap alone is not treated as similarity.",
        "Similarity scores are weighted local metadata comparisons, not probabilities.",
        "No genre metadata is available in this library.",
        "Reference title not found in this library.",
        "Reference title matches multiple items; refine the title.",
        "Missing runtime is estimated at 24 minutes per episode.",
        "Titles with unknown episode totals were excluded from duration estimates.",
        "“Short anime” uses the explicit heuristic of fewer than 13 episodes.",
        "“Short manga” uses the explicit heuristic of fewer than 50 chapters.",
        "“Long anime” uses the explicit heuristic of at least 24 episodes.",
        "“Long manga” uses the explicit heuristic of more than 100 chapters.",
    )
    _NATURAL_SEARCH_TRANSLATIONS = {
        "ja": (
            "標準検索", "自然言語検索", "タイトルまたはキーワードで検索…",
            "ライブラリについて質問（例：評価8以上の完了済みファンタジーアニメ）",
            "検索", "解釈結果", "結果：{count}件", "条件を編集", "条件を削除",
            "週末の視聴時間（0＝未設定）", "週末に視聴できる時間を設定します。",
            "クエリの解釈は英語に対応しています。他の言語は解析されません。",
            "上位結果の説明", "類似度", "推定", "検索するクエリを入力してください。",
            "アニメの評価は0から10の範囲で指定してください。",
            "ローカルライブラリに人気度データはありません。",
            "シーズン数は保存されていないため、1シーズンの条件を確認できません。",
            "一般的な編集日時は保存されません。開始、進捗、完了、状態変更の日付を使用してください。",
            "視聴時間を設定するまで週末に完了できるか不明です。残り時間順に表示します。",
            "共有メタデータが不足しています。ジャンルの一致だけでは類似度を判定しません。",
            "類似度はローカルメタデータの重み付き比較であり、確率ではありません。",
            "ライブラリにジャンル情報がありません。", "参照タイトルがライブラリに見つかりません。",
            "参照タイトルに複数の項目が一致しました。タイトルを絞り込んでください。",
            "実行時間がない場合、1話あたり24分として推定します。",
            "話数が不明なタイトルは所要時間の推定から除外しました。",
            "「短いアニメ」は13話未満として判定します。",
            "「短い漫画」は50話未満として判定します。",
            "「長いアニメ」は24話以上として判定します。",
            "「長い漫画」は100話を超えるものとして判定します。",
        ),
        "hi": (
            "सामान्य खोज", "प्राकृतिक भाषा खोज", "शीर्षक या कीवर्ड से खोजें…",
            "अपनी लाइब्रेरी के बारे में पूछें, जैसे 8 से अधिक रेटिंग वाले पूर्ण फैंटेसी एनीमे",
            "खोजें", "इस रूप में समझा गया", "परिणाम: {count} शीर्षक", "शर्त संपादित करें",
            "शर्त हटाएँ", "सप्ताहांत देखने के घंटे (0 = सेट नहीं)", "सप्ताहांत के लिए स्थानीय देखने का समय तय करें।",
            "क्वेरी की समझ अंग्रेज़ी में उपलब्ध है; अन्य भाषाएँ पार्स नहीं की जातीं।",
            "शीर्ष परिणामों की व्याख्या", "समानता", "अनुमानित", "अपनी लाइब्रेरी खोजने के लिए क्वेरी दर्ज करें।",
            "एनीमे रेटिंग 0 से 10 के बीच होनी चाहिए।", "स्थानीय लाइब्रेरी में लोकप्रियता डेटा उपलब्ध नहीं है।",
            "सीज़न की संख्या लाइब्रेरी में संग्रहीत नहीं है, इसलिए एक-सीज़न क्वेरी सत्यापित नहीं हो सकती।",
            "सामान्य संपादन समय संग्रहीत नहीं है; शुरुआत, प्रगति, पूर्णता या स्थिति-परिवर्तन की तारीखें उपयोग करें।",
            "देखने के घंटे तय होने तक सप्ताहांत में पूरा होना अज्ञात है; परिणाम शेष अवधि के अनुसार हैं।",
            "समानता रैंक करने के लिए साझा मेटाडेटा अपर्याप्त है; केवल शैली का मेल पर्याप्त नहीं है।",
            "समानता स्कोर स्थानीय मेटाडेटा की भारित तुलना है, संभावना नहीं।",
            "इस लाइब्रेरी में शैली का मेटाडेटा उपलब्ध नहीं है।", "संदर्भ शीर्षक इस लाइब्रेरी में नहीं मिला।",
            "इस संदर्भ शीर्षक से कई आइटम मेल खाते हैं। शीर्षक को स्पष्ट करें।",
            "अवधि उपलब्ध न होने पर प्रति एपिसोड 24 मिनट का अनुमान लगाया जाता है।",
            "अज्ञात एपिसोड संख्या वाले शीर्षक अवधि अनुमान से हटाए गए।",
            "“छोटा एनीमे” 13 से कम एपिसोड माना जाता है।", "“छोटी manga” 50 से कम अध्याय मानी जाती है।",
            "“लंबा एनीमे” कम से कम 24 एपिसोड माना जाता है।", "“लंबी manga” 100 से अधिक अध्याय मानी जाती है।",
        ),
        "ko": (
            "일반 검색", "자연어 검색", "제목 또는 키워드 검색…",
            "라이브러리에 대해 질문하세요. 예: 평점 8 초과 판타지 완결 애니",
            "검색", "다음과 같이 해석됨", "결과: 제목 {count}개", "조건 편집", "조건 제거",
            "주말 시청 시간(0 = 미설정)", "주말에 시청할 수 있는 로컬 시간을 설정합니다.",
            "쿼리 해석은 영어만 지원하며 다른 언어는 분석하지 않습니다.",
            "상위 결과 설명", "유사도", "예상", "라이브러리를 검색할 쿼리를 입력하세요.",
            "애니메이션 평점은 0에서 10 사이여야 합니다.", "로컬 라이브러리에 인기도 데이터가 없습니다.",
            "시즌 수가 저장되지 않아 한 시즌 조건을 확인할 수 없습니다.",
            "일반 수정 시간은 저장되지 않습니다. 시작, 진행, 완료 또는 상태 변경 날짜를 사용하세요.",
            "시청 시간을 설정하기 전에는 주말 완료 가능 여부를 알 수 없습니다. 남은 시간순으로 표시합니다.",
            "유사도 순위를 매길 공유 메타데이터가 부족합니다. 장르 일치만으로 유사도를 판단하지 않습니다.",
            "유사도 점수는 로컬 메타데이터의 가중 비교이며 확률이 아닙니다.",
            "라이브러리에 장르 메타데이터가 없습니다.", "참조 제목을 라이브러리에서 찾을 수 없습니다.",
            "참조 제목과 일치하는 항목이 여러 개입니다. 제목을 구체화하세요.",
            "재생 시간이 없으면 에피소드당 24분으로 추정합니다.",
            "에피소드 수를 알 수 없는 제목은 시간 추정에서 제외했습니다.",
            "‘짧은 애니’는 13화 미만을 기준으로 합니다.", "‘짧은 만화’는 50화 미만을 기준으로 합니다.",
            "‘긴 애니’는 24화 이상을 기준으로 합니다.", "‘긴 만화’는 100화를 초과하는 것을 기준으로 합니다.",
        ),
        "zh-Hans": (
            "标准搜索", "自然语言搜索", "按标题或关键词搜索…",
            "询问你的媒体库，例如：评分高于 8 的已完结奇幻动画",
            "搜索", "解释为", "结果：{count} 个标题", "编辑条件", "移除条件",
            "周末观看时长（0 = 未设置）", "设置本地周末观看时长预算。",
            "目前仅支持解析英文查询；其他语言不会被解析。",
            "热门结果说明", "相似度", "估算", "请输入搜索媒体库的查询。",
            "动画评分必须介于 0 到 10 之间。", "本地媒体库没有人气数据。",
            "媒体库未存储季数，因此无法验证单季查询。",
            "媒体库未存储通用编辑时间；请改用开始、进度、完成或状态变更日期。",
            "设置观看时长前无法确定能否在周末看完；结果按剩余时长排序。",
            "缺少足够的共享元数据来排序；仅有类型重合不会被视为相似。",
            "相似度是本地元数据的加权比较，并非概率。",
            "媒体库没有类型元数据。", "媒体库中找不到参考标题。",
            "多个条目匹配此参考标题，请进一步明确标题。",
            "缺少时长数据时按每集 24 分钟估算。",
            "已从时长估算中排除集数未知的标题。",
            "“短篇动画”按少于 13 集估算。", "“短篇漫画”按少于 50 话估算。",
            "“长篇动画”按至少 24 集估算。", "“长篇漫画”按超过 100 话估算。",
        ),
        "es": (
            "Búsqueda estándar", "Búsqueda en lenguaje natural", "Buscar por título o palabra clave…",
            "Pregunta sobre tu biblioteca, p. ej., anime fantástico completado con nota superior a 8",
            "Buscar", "Interpretado como", "Resultados: {count} títulos", "Editar condición", "Quitar condición",
            "Horas de visualización del fin de semana (0 = sin configurar)", "Define un límite local de horas para el fin de semana.",
            "La interpretación de consultas solo admite inglés; no se analizan otros idiomas.",
            "Explicaciones de los mejores resultados", "Similitud", "Estimado",
            "Introduce una consulta para buscar en tu biblioteca.", "Las notas de anime deben estar entre 0 y 10.",
            "La biblioteca local no contiene datos de popularidad.",
            "La biblioteca no guarda el número de temporadas, así que no se pueden verificar consultas de una temporada.",
            "No se guarda una fecha general de edición; usa fechas de inicio, progreso, finalización o cambio de estado.",
            "La viabilidad del fin de semana es desconocida hasta configurar las horas; se ordena por duración restante.",
            "No hay suficientes metadatos compartidos para ordenar; coincidir solo en género no indica similitud.",
            "La similitud es una comparación ponderada de metadatos locales, no una probabilidad.",
            "No hay metadatos de géneros en esta biblioteca.", "No se encontró el título de referencia en esta biblioteca.",
            "Varios elementos coinciden con el título de referencia; concreta el título.",
            "Si falta la duración, se estiman 24 minutos por episodio.",
            "Se excluyeron de la estimación los títulos con número de episodios desconocido.",
            "«Anime corto» se estima como menos de 13 episodios.",
            "«Manga corto» se estima como menos de 50 capítulos.",
            "«Anime largo» se estima como al menos 24 episodios.",
            "«Manga largo» se estima como más de 100 capítulos.",
        ),
        "ar": (
            "بحث عادي", "البحث باللغة الطبيعية", "البحث بالعنوان أو الكلمة المفتاحية…",
            "اسأل عن مكتبتك، مثل: أنمي خيال مكتمل بتقييم أعلى من 8",
            "بحث", "تم التفسير كـ", "النتائج: {count} عنوانًا", "تعديل الشرط", "إزالة الشرط",
            "ساعات المشاهدة في عطلة نهاية الأسبوع (0 = غير محدد)", "حدد ميزانية محلية لوقت المشاهدة في عطلة نهاية الأسبوع.",
            "فهم الاستعلامات متاح باللغة الإنجليزية؛ ولا تُحلل اللغات الأخرى.",
            "تفسيرات أفضل النتائج", "التشابه", "تقديري", "أدخل استعلامًا للبحث في مكتبتك.",
            "يجب أن يكون تقييم الأنمي بين 0 و10.", "بيانات الشعبية غير متاحة في المكتبة المحلية.",
            "عدد المواسم غير محفوظ في المكتبة، لذا لا يمكن التحقق من استعلام موسم واحد.",
            "لا يُحفظ وقت تعديل عام؛ استخدم تواريخ البدء أو التقدم أو الإكمال أو تغيير الحالة.",
            "لا يمكن تحديد إمكانية الإكمال في عطلة الأسبوع قبل ضبط الساعات؛ تُرتب النتائج حسب الوقت المتبقي.",
            "لا توجد بيانات وصفية مشتركة كافية للترتيب؛ تشابه النوع وحده لا يثبت التشابه.",
            "درجات التشابه مقارنة موزونة للبيانات المحلية وليست احتمالات.",
            "لا تتوفر بيانات الأنواع في هذه المكتبة.", "لم يُعثر على العنوان المرجعي في هذه المكتبة.",
            "تطابق عدة عناصر هذا العنوان المرجعي؛ يرجى تحديد العنوان بدقة.",
            "عند غياب مدة الحلقة، يُقدّر طولها بـ24 دقيقة.",
            "استُبعدت العناوين ذات عدد الحلقات المجهول من تقديرات المدة.",
            "يُقدّر «الأنمي القصير» بأقل من 13 حلقة.", "تُقدّر «المانغا القصيرة» بأقل من 50 فصلًا.",
            "يُقدّر «الأنمي الطويل» بـ24 حلقة على الأقل.", "تُقدّر «المانغا الطويلة» بأكثر من 100 فصل.",
        ),
        "fr": (
            "Recherche standard", "Recherche en langage naturel", "Rechercher par titre ou mot-clé…",
            "Interrogez votre bibliothèque, p. ex. anime fantasy terminé noté au-dessus de 8",
            "Rechercher", "Interprété comme", "Résultats : {count} titres", "Modifier la condition", "Supprimer la condition",
            "Heures de visionnage le week-end (0 = non défini)", "Définir un budget local de visionnage pour le week-end.",
            "L’interprétation des requêtes est en anglais uniquement ; les autres langues ne sont pas analysées.",
            "Explications des meilleurs résultats", "Similarité", "Estimé",
            "Saisissez une requête pour rechercher dans votre bibliothèque.", "Les notes d’anime doivent être comprises entre 0 et 10.",
            "Les données de popularité ne sont pas disponibles dans la bibliothèque locale.",
            "Le nombre de saisons n’est pas enregistré ; les requêtes sur une saison ne peuvent pas être vérifiées.",
            "Aucune date générale de modification n’est enregistrée ; utilisez les dates de début, progression, fin ou changement de statut.",
            "La faisabilité du week-end est inconnue tant que les heures ne sont pas définies ; tri par durée restante.",
            "Métadonnées partagées insuffisantes pour classer ; un genre commun seul n’indique pas une similarité.",
            "Les scores de similarité sont des comparaisons pondérées de métadonnées locales, pas des probabilités.",
            "Aucune métadonnée de genre n’est disponible dans cette bibliothèque.", "Titre de référence introuvable dans cette bibliothèque.",
            "Plusieurs éléments correspondent à ce titre de référence ; précisez le titre.",
            "Sans durée renseignée, l’estimation utilise 24 minutes par épisode.",
            "Les titres dont le nombre d’épisodes est inconnu sont exclus des estimations.",
            "« Anime court » correspond à moins de 13 épisodes.", "« Manga court » correspond à moins de 50 chapitres.",
            "« Anime long » correspond à au moins 24 épisodes.", "« Manga long » correspond à plus de 100 chapitres.",
        ),
        "bn": (
            "সাধারণ অনুসন্ধান", "স্বাভাবিক ভাষায় অনুসন্ধান", "শিরোনাম বা কীওয়ার্ড দিয়ে খুঁজুন…",
            "আপনার লাইব্রেরি সম্পর্কে জিজ্ঞাসা করুন, যেমন ৮-এর বেশি রেটিংয়ের সম্পন্ন ফ্যান্টাসি অ্যানিমে",
            "অনুসন্ধান", "এভাবে ব্যাখ্যা করা হয়েছে", "ফলাফল: {count}টি শিরোনাম", "শর্ত সম্পাদনা", "শর্ত সরান",
            "সপ্তাহান্তে দেখার ঘণ্টা (0 = সেট করা নেই)", "সপ্তাহান্তের স্থানীয় দেখার সময়সীমা নির্ধারণ করুন।",
            "কোয়েরি বোঝার সুবিধা শুধু ইংরেজিতে; অন্য ভাষা বিশ্লেষণ করা হয় না।",
            "শীর্ষ ফলাফলের ব্যাখ্যা", "সাদৃশ্য", "আনুমানিক",
            "লাইব্রেরি অনুসন্ধান করতে একটি কোয়েরি লিখুন।", "অ্যানিমের রেটিং ০ থেকে ১০-এর মধ্যে হতে হবে।",
            "স্থানীয় লাইব্রেরিতে জনপ্রিয়তার তথ্য নেই।",
            "লাইব্রেরিতে সিজনের সংখ্যা সংরক্ষিত নয়, তাই এক-সিজনের কোয়েরি যাচাই করা যায় না।",
            "সাধারণ সম্পাদনার সময় সংরক্ষিত নেই; শুরু, অগ্রগতি, সমাপ্তি বা অবস্থা পরিবর্তনের তারিখ ব্যবহার করুন।",
            "দেখার ঘণ্টা সেট না করা পর্যন্ত সপ্তাহান্তে শেষ করা যাবে কি না জানা যায় না; অবশিষ্ট সময় অনুযায়ী সাজানো হয়।",
            "র‌্যাঙ্কের জন্য যথেষ্ট অভিন্ন মেটাডেটা নেই; শুধু ঘরানা মিলে গেলে সাদৃশ্য ধরা হয় না।",
            "সাদৃশ্য স্কোর স্থানীয় মেটাডেটার ওজনযুক্ত তুলনা, সম্ভাবনা নয়।",
            "এই লাইব্রেরিতে ঘরানার মেটাডেটা নেই।", "এই লাইব্রেরিতে রেফারেন্স শিরোনাম পাওয়া যায়নি।",
            "একাধিক আইটেম রেফারেন্স শিরোনামের সঙ্গে মেলে; শিরোনামটি নির্দিষ্ট করুন।",
            "সময়কাল না থাকলে প্রতি পর্বে ২৪ মিনিট ধরে অনুমান করা হয়।",
            "পর্বের সংখ্যা অজানা এমন শিরোনাম সময়ের হিসাব থেকে বাদ দেওয়া হয়েছে।",
            "“ছোট অ্যানিমে” বলতে ১৩টির কম পর্ব বোঝায়।", "“ছোট মাঙ্গা” বলতে ৫০টির কম অধ্যায় বোঝায়।",
            "“দীর্ঘ অ্যানিমে” বলতে অন্তত ২৪টি পর্ব বোঝায়।", "“দীর্ঘ মাঙ্গা” বলতে ১০০টির বেশি অধ্যায় বোঝায়।",
        ),
        "pt": (
            "Pesquisa padrão", "Pesquisa em linguagem natural", "Pesquisar por título ou palavra-chave…",
            "Pergunte sobre sua biblioteca, por exemplo, anime de fantasia concluído com nota acima de 8",
            "Pesquisar", "Interpretado como", "Resultados: {count} títulos", "Editar condição", "Remover condição",
            "Horas de exibição no fim de semana (0 = não definido)", "Defina um limite local de horas para o fim de semana.",
            "A interpretação de consultas está disponível em inglês; outros idiomas não são analisados.",
            "Explicações dos melhores resultados", "Similaridade", "Estimado",
            "Digite uma consulta para pesquisar sua biblioteca.", "As notas de anime devem estar entre 0 e 10.",
            "Dados de popularidade não estão disponíveis na biblioteca local.",
            "A biblioteca não armazena o número de temporadas, então consultas de uma temporada não podem ser verificadas.",
            "A data geral de edição não é armazenada; use datas de início, progresso, conclusão ou mudança de status.",
            "A viabilidade no fim de semana é desconhecida até definir as horas; os resultados são ordenados pelo tempo restante.",
            "Metadados compartilhados insuficientes para classificar; gênero em comum sozinho não indica similaridade.",
            "As notas de similaridade são comparações ponderadas de metadados locais, não probabilidades.",
            "Não há metadados de gênero nesta biblioteca.", "Título de referência não encontrado nesta biblioteca.",
            "Vários itens correspondem ao título de referência; refine o título.",
            "Sem a duração, estima-se 24 minutos por episódio.",
            "Títulos sem número de episódios conhecido foram excluídos das estimativas.",
            "“Anime curto” considera menos de 13 episódios.", "“Mangá curto” considera menos de 50 capítulos.",
            "“Anime longo” considera pelo menos 24 episódios.", "“Mangá longo” considera mais de 100 capítulos.",
        ),
        "id": (
            "Pencarian Standar", "Pencarian Bahasa Alami", "Cari berdasarkan judul atau kata kunci…",
            "Tanyakan tentang koleksi Anda, misalnya anime fantasi selesai dengan nilai di atas 8",
            "Cari", "Diartikan sebagai", "Hasil: {count} judul", "Edit kondisi", "Hapus kondisi",
            "Jam menonton akhir pekan (0 = belum diatur)", "Atur anggaran waktu menonton lokal untuk akhir pekan.",
            "Pemahaman kueri hanya mendukung bahasa Inggris; bahasa lain tidak diproses.",
            "Penjelasan hasil teratas", "Kemiripan", "Perkiraan",
            "Masukkan kueri untuk mencari koleksi Anda.", "Nilai anime harus antara 0 dan 10.",
            "Data popularitas tidak tersedia di koleksi lokal.",
            "Jumlah musim tidak disimpan, sehingga kueri satu musim tidak dapat diverifikasi.",
            "Waktu edit umum tidak disimpan; gunakan tanggal mulai, progres, selesai, atau perubahan status.",
            "Kelayakan akhir pekan belum diketahui sampai jam menonton diatur; hasil diurutkan menurut durasi tersisa.",
            "Metadata bersama tidak cukup untuk mengurutkan; genre yang sama saja bukan bukti kemiripan.",
            "Skor kemiripan adalah perbandingan berbobot metadata lokal, bukan probabilitas.",
            "Metadata genre tidak tersedia di koleksi ini.", "Judul referensi tidak ditemukan di koleksi ini.",
            "Beberapa item cocok dengan judul referensi; perjelas judulnya.",
            "Jika durasi tidak tersedia, perkiraan menggunakan 24 menit per episode.",
            "Judul tanpa jumlah episode diketahui dikecualikan dari perkiraan durasi.",
            "“Anime pendek” berarti kurang dari 13 episode.", "“Manga pendek” berarti kurang dari 50 bab.",
            "“Anime panjang” berarti setidaknya 24 episode.", "“Manga panjang” berarti lebih dari 100 bab.",
        ),
        "ur": (
            "معیاری تلاش", "قدرتی زبان میں تلاش", "عنوان یا کلیدی لفظ سے تلاش کریں…",
            "اپنی لائبریری کے بارے میں پوچھیں، مثلاً 8 سے زیادہ درجہ بندی والا مکمل فینٹسی اینیمے",
            "تلاش", "اس طرح سمجھا گیا", "نتائج: {count} عنوانات", "شرط میں ترمیم", "شرط ہٹائیں",
            "اختتامِ ہفتہ دیکھنے کے گھنٹے (0 = مقرر نہیں)", "اختتامِ ہفتہ کے مقامی دیکھنے کے وقت کی حد مقرر کریں۔",
            "استفسار کی سمجھ صرف انگریزی میں دستیاب ہے؛ دوسری زبانیں پارس نہیں ہوتیں۔",
            "بہترین نتائج کی وضاحت", "مماثلت", "تخمینہ",
            "لائبریری تلاش کرنے کے لیے استفسار درج کریں۔", "اینیمے کی درجہ بندی 0 سے 10 کے درمیان ہونی چاہیے۔",
            "مقامی لائبریری میں مقبولیت کا ڈیٹا دستیاب نہیں۔",
            "لائبریری میں سیزن کی تعداد محفوظ نہیں، اس لیے ایک سیزن کی تلاش کی تصدیق نہیں ہو سکتی۔",
            "عام ترمیم کا وقت محفوظ نہیں؛ آغاز، پیش رفت، تکمیل یا حالت کی تبدیلی کی تاریخیں استعمال کریں۔",
            "دیکھنے کے گھنٹے مقرر ہونے تک اختتامِ ہفتہ کی تکمیل معلوم نہیں؛ نتائج باقی وقت کے مطابق ہیں۔",
            "درجہ بندی کے لیے مشترکہ میٹا ڈیٹا ناکافی ہے؛ صرف صنف کا میل مماثلت نہیں سمجھا جاتا۔",
            "مماثلت کے اسکور مقامی میٹا ڈیٹا کا وزنی موازنہ ہیں، امکانات نہیں۔",
            "اس لائبریری میں اصناف کا میٹا ڈیٹا موجود نہیں۔", "حوالہ عنوان اس لائبریری میں نہیں ملا۔",
            "کئی اندراجات اس حوالہ عنوان سے ملتے ہیں؛ عنوان مزید واضح کریں۔",
            "دورانیہ نہ ہونے پر فی قسط 24 منٹ کا اندازہ لگایا جاتا ہے۔",
            "نامعلوم اقساط والے عنوانات کو دورانیے کے اندازے سے خارج کیا گیا۔",
            "“مختصر اینیمے” میں 13 سے کم اقساط شامل ہیں۔", "“مختصر مانگا” میں 50 سے کم ابواب شامل ہیں۔",
            "“طویل اینیمے” میں کم از کم 24 اقساط شامل ہیں۔", "“طویل مانگا” میں 100 سے زیادہ ابواب شامل ہیں۔",
        ),
    }
    _NATURAL_SEARCH_EXTRA_TRANSLATIONS = {
        "ja": {
            "Weekend runtime estimates are available only for Anime.": "週末の所要時間の推定はアニメのみ対応しています。",
            "Reading statuses cannot be combined with an Anime-only category.": "読書状態はアニメのみのカテゴリと組み合わせられません。",
            "Watching statuses cannot be combined with a literature-only category.": "視聴状態は文学作品のみのカテゴリと組み合わせられません。",
            "Progress percentages must be between 0 and 100.": "進捗率は0から100の範囲で指定してください。",
            "Use valid ISO dates in YYYY-MM-DD format.": "YYYY-MM-DD形式の有効なISO日付を使用してください。",
            "Added dates are unavailable; database insertion order is used.": "追加日は利用できないため、データベースの登録順を使用します。",
            "The query contains an unsupported search condition.": "クエリに未対応の検索条件が含まれています。",
            "Ratings are available only for Anime records.": "評価はアニメ項目でのみ利用できます。",
            "Episode counts apply only to Anime records.": "エピソード数の条件はアニメ項目にのみ適用されます。",
            "Chapter counts apply only to Manga, Manhwa, and Manhua.": "話数の条件は漫画、韓国漫画、中国漫画にのみ適用されます。",
            "The query requests mutually exclusive statuses.": "クエリに同時に成立しない状態が指定されています。",
            "The rating conditions contradict each other.": "評価条件が矛盾しています。",
            "Specify a library title to compare with.": "比較するライブラリ内のタイトルを指定してください。",
            "The start date must be on or before the end date.": "開始日は終了日以前の日付にしてください。",
        },
        "hi": {
            "Weekend runtime estimates are available only for Anime.": "सप्ताहांत अवधि का अनुमान केवल एनीमे के लिए उपलब्ध है।",
            "Reading statuses cannot be combined with an Anime-only category.": "पढ़ने की स्थिति को केवल एनीमे श्रेणी के साथ नहीं जोड़ा जा सकता।",
            "Watching statuses cannot be combined with a literature-only category.": "देखने की स्थिति को केवल साहित्य श्रेणी के साथ नहीं जोड़ा जा सकता।",
            "Progress percentages must be between 0 and 100.": "प्रगति प्रतिशत 0 से 100 के बीच होना चाहिए।",
            "Use valid ISO dates in YYYY-MM-DD format.": "YYYY-MM-DD प्रारूप में मान्य ISO तारीखें उपयोग करें।",
            "Added dates are unavailable; database insertion order is used.": "जोड़े जाने की तारीखें उपलब्ध नहीं हैं; डेटाबेस क्रम उपयोग किया जाता है।",
            "The query contains an unsupported search condition.": "क्वेरी में असमर्थित खोज शर्त है।",
            "Ratings are available only for Anime records.": "रेटिंग केवल एनीमे रिकॉर्ड के लिए उपलब्ध हैं।",
            "Episode counts apply only to Anime records.": "एपिसोड संख्या की शर्तें केवल एनीमे रिकॉर्ड पर लागू होती हैं।",
            "Chapter counts apply only to Manga, Manhwa, and Manhua.": "अध्याय संख्या की शर्तें केवल मंगा, मनह्वा और मनहुआ पर लागू होती हैं।",
            "The query requests mutually exclusive statuses.": "क्वेरी में परस्पर विरोधी स्थितियाँ हैं।",
            "The rating conditions contradict each other.": "रेटिंग की शर्तें एक-दूसरे का खंडन करती हैं।",
            "Specify a library title to compare with.": "तुलना के लिए लाइब्रेरी का शीर्षक बताएँ।",
            "The start date must be on or before the end date.": "शुरुआत की तारीख समाप्ति की तारीख से पहले या उसी दिन होनी चाहिए।",
        },
        "ko": {
            "Weekend runtime estimates are available only for Anime.": "주말 시청 시간 추정은 애니메이션에만 제공됩니다.",
            "Reading statuses cannot be combined with an Anime-only category.": "읽기 상태는 애니메이션 전용 범주와 함께 사용할 수 없습니다.",
            "Watching statuses cannot be combined with a literature-only category.": "시청 상태는 문학 전용 범주와 함께 사용할 수 없습니다.",
            "Progress percentages must be between 0 and 100.": "진행률은 0에서 100 사이여야 합니다.",
            "Use valid ISO dates in YYYY-MM-DD format.": "YYYY-MM-DD 형식의 유효한 ISO 날짜를 사용하세요.",
            "Added dates are unavailable; database insertion order is used.": "추가 날짜가 없어 데이터베이스 입력 순서를 사용합니다.",
            "The query contains an unsupported search condition.": "쿼리에 지원되지 않는 검색 조건이 있습니다.",
            "Ratings are available only for Anime records.": "평점은 애니메이션 항목에만 제공됩니다.",
            "Episode counts apply only to Anime records.": "에피소드 수 조건은 애니메이션 항목에만 적용됩니다.",
            "Chapter counts apply only to Manga, Manhwa, and Manhua.": "챕터 수 조건은 만화, 만화(한국), 만화(중국)에만 적용됩니다.",
            "The query requests mutually exclusive statuses.": "쿼리에 서로 양립할 수 없는 상태가 지정되었습니다.",
            "The rating conditions contradict each other.": "평점 조건이 서로 모순됩니다.",
            "Specify a library title to compare with.": "비교할 라이브러리 제목을 지정하세요.",
            "The start date must be on or before the end date.": "시작 날짜는 종료 날짜와 같거나 이전이어야 합니다.",
        },
        "zh-Hans": {
            "Weekend runtime estimates are available only for Anime.": "周末时长估算仅适用于动画。",
            "Reading statuses cannot be combined with an Anime-only category.": "阅读状态不能与仅动画类别同时使用。",
            "Watching statuses cannot be combined with a literature-only category.": "观看状态不能与仅文学类别同时使用。",
            "Progress percentages must be between 0 and 100.": "进度百分比必须介于 0 到 100 之间。",
            "Use valid ISO dates in YYYY-MM-DD format.": "请使用 YYYY-MM-DD 格式的有效 ISO 日期。",
            "Added dates are unavailable; database insertion order is used.": "添加日期不可用；使用数据库插入顺序。",
            "The query contains an unsupported search condition.": "查询包含不受支持的搜索条件。",
            "Ratings are available only for Anime records.": "评分仅适用于动画条目。",
            "Episode counts apply only to Anime records.": "集数条件仅适用于动画条目。",
            "Chapter counts apply only to Manga, Manhwa, and Manhua.": "话数条件仅适用于漫画、韩漫和中国漫画。",
            "The query requests mutually exclusive statuses.": "查询指定了互斥的状态。",
            "The rating conditions contradict each other.": "评分条件互相矛盾。",
            "Specify a library title to compare with.": "请指定要比较的媒体库标题。",
            "The start date must be on or before the end date.": "开始日期必须早于或等于结束日期。",
        },
        "es": {
            "Weekend runtime estimates are available only for Anime.": "Las estimaciones de duración del fin de semana solo están disponibles para anime.",
            "Reading statuses cannot be combined with an Anime-only category.": "Los estados de lectura no se pueden combinar con una categoría exclusiva de anime.",
            "Watching statuses cannot be combined with a literature-only category.": "Los estados de visualización no se pueden combinar con una categoría exclusiva de literatura.",
            "Progress percentages must be between 0 and 100.": "El porcentaje de progreso debe estar entre 0 y 100.",
            "Use valid ISO dates in YYYY-MM-DD format.": "Usa fechas ISO válidas con el formato AAAA-MM-DD.",
            "Added dates are unavailable; database insertion order is used.": "No hay fechas de adición; se usa el orden de inserción de la base de datos.",
            "The query contains an unsupported search condition.": "La consulta contiene una condición de búsqueda no admitida.",
            "Ratings are available only for Anime records.": "Las valoraciones solo están disponibles para registros de anime.",
            "Episode counts apply only to Anime records.": "El número de episodios solo se aplica a registros de anime.",
            "Chapter counts apply only to Manga, Manhwa, and Manhua.": "El número de capítulos solo se aplica a manga, manhwa y manhua.",
            "The query requests mutually exclusive statuses.": "La consulta solicita estados incompatibles.",
            "The rating conditions contradict each other.": "Las condiciones de valoración se contradicen.",
            "Specify a library title to compare with.": "Especifica un título de la biblioteca para comparar.",
            "The start date must be on or before the end date.": "La fecha inicial debe ser anterior o igual a la fecha final.",
        },
        "ar": {
            "Weekend runtime estimates are available only for Anime.": "تقديرات مدة المشاهدة في عطلة الأسبوع متاحة للأنمي فقط.",
            "Reading statuses cannot be combined with an Anime-only category.": "لا يمكن دمج حالات القراءة مع فئة الأنمي فقط.",
            "Watching statuses cannot be combined with a literature-only category.": "لا يمكن دمج حالات المشاهدة مع فئة الأدب فقط.",
            "Progress percentages must be between 0 and 100.": "يجب أن تكون نسبة التقدم بين 0 و100.",
            "Use valid ISO dates in YYYY-MM-DD format.": "استخدم تواريخ ISO صالحة بتنسيق YYYY-MM-DD.",
            "Added dates are unavailable; database insertion order is used.": "تواريخ الإضافة غير متاحة؛ يُستخدم ترتيب إدراج قاعدة البيانات.",
            "The query contains an unsupported search condition.": "يتضمن الاستعلام شرط بحث غير مدعوم.",
            "Ratings are available only for Anime records.": "التقييمات متاحة لعناصر الأنمي فقط.",
            "Episode counts apply only to Anime records.": "شروط عدد الحلقات تنطبق على عناصر الأنمي فقط.",
            "Chapter counts apply only to Manga, Manhwa, and Manhua.": "شروط عدد الفصول تنطبق على المانغا والمانهوا والمانهوا الصينية فقط.",
            "The query requests mutually exclusive statuses.": "يطلب الاستعلام حالات متعارضة.",
            "The rating conditions contradict each other.": "شروط التقييم متناقضة.",
            "Specify a library title to compare with.": "حدد عنوانًا من المكتبة للمقارنة.",
            "The start date must be on or before the end date.": "يجب أن يكون تاريخ البدء قبل تاريخ الانتهاء أو مساويًا له.",
        },
        "fr": {
            "Weekend runtime estimates are available only for Anime.": "Les estimations de durée du week-end concernent uniquement les anime.",
            "Reading statuses cannot be combined with an Anime-only category.": "Les statuts de lecture ne peuvent pas être associés à une catégorie anime uniquement.",
            "Watching statuses cannot be combined with a literature-only category.": "Les statuts de visionnage ne peuvent pas être associés à une catégorie littérature uniquement.",
            "Progress percentages must be between 0 and 100.": "Le pourcentage de progression doit être compris entre 0 et 100.",
            "Use valid ISO dates in YYYY-MM-DD format.": "Utilisez des dates ISO valides au format AAAA-MM-JJ.",
            "Added dates are unavailable; database insertion order is used.": "Les dates d’ajout sont indisponibles ; l’ordre d’insertion de la base est utilisé.",
            "The query contains an unsupported search condition.": "La requête contient une condition de recherche non prise en charge.",
            "Ratings are available only for Anime records.": "Les notes ne sont disponibles que pour les anime.",
            "Episode counts apply only to Anime records.": "Le nombre d’épisodes ne s’applique qu’aux anime.",
            "Chapter counts apply only to Manga, Manhwa, and Manhua.": "Le nombre de chapitres ne s’applique qu’aux manga, manhwa et manhua.",
            "The query requests mutually exclusive statuses.": "La requête demande des statuts incompatibles.",
            "The rating conditions contradict each other.": "Les conditions de note se contredisent.",
            "Specify a library title to compare with.": "Indiquez un titre de la bibliothèque à comparer.",
            "The start date must be on or before the end date.": "La date de début doit précéder ou être égale à la date de fin.",
        },
        "bn": {
            "Weekend runtime estimates are available only for Anime.": "সপ্তাহান্তের সময়ের হিসাব শুধু অ্যানিমের জন্য উপলভ্য।",
            "Reading statuses cannot be combined with an Anime-only category.": "পড়ার অবস্থা শুধু অ্যানিমে বিভাগের সঙ্গে ব্যবহার করা যায় না।",
            "Watching statuses cannot be combined with a literature-only category.": "দেখার অবস্থা শুধু সাহিত্য বিভাগের সঙ্গে ব্যবহার করা যায় না।",
            "Progress percentages must be between 0 and 100.": "অগ্রগতির শতাংশ ০ থেকে ১০০-এর মধ্যে হতে হবে।",
            "Use valid ISO dates in YYYY-MM-DD format.": "YYYY-MM-DD বিন্যাসে বৈধ ISO তারিখ ব্যবহার করুন।",
            "Added dates are unavailable; database insertion order is used.": "যোগ করার তারিখ নেই; ডেটাবেসের সন্নিবেশ ক্রম ব্যবহার করা হচ্ছে।",
            "The query contains an unsupported search condition.": "কোয়েরিতে অসমর্থিত অনুসন্ধান শর্ত রয়েছে।",
            "Ratings are available only for Anime records.": "রেটিং শুধু অ্যানিমে রেকর্ডের জন্য উপলভ্য।",
            "Episode counts apply only to Anime records.": "পর্বের সংখ্যার শর্ত শুধু অ্যানিমে রেকর্ডে প্রযোজ্য।",
            "Chapter counts apply only to Manga, Manhwa, and Manhua.": "অধ্যায়ের সংখ্যার শর্ত শুধু মাঙ্গা, মানহওয়া ও মানহুয়াতে প্রযোজ্য।",
            "The query requests mutually exclusive statuses.": "কোয়েরিতে পরস্পরবিরোধী অবস্থা চাওয়া হয়েছে।",
            "The rating conditions contradict each other.": "রেটিংয়ের শর্তগুলো পরস্পরবিরোধী।",
            "Specify a library title to compare with.": "তুলনার জন্য লাইব্রেরির একটি শিরোনাম উল্লেখ করুন।",
            "The start date must be on or before the end date.": "শুরুর তারিখ শেষের তারিখের আগে বা একই দিনে হতে হবে।",
        },
        "pt": {
            "Weekend runtime estimates are available only for Anime.": "As estimativas de duração do fim de semana estão disponíveis apenas para anime.",
            "Reading statuses cannot be combined with an Anime-only category.": "Status de leitura não pode ser combinado com uma categoria exclusiva de anime.",
            "Watching statuses cannot be combined with a literature-only category.": "Status de exibição não pode ser combinado com uma categoria exclusiva de literatura.",
            "Progress percentages must be between 0 and 100.": "A porcentagem de progresso deve estar entre 0 e 100.",
            "Use valid ISO dates in YYYY-MM-DD format.": "Use datas ISO válidas no formato AAAA-MM-DD.",
            "Added dates are unavailable; database insertion order is used.": "As datas de adição não estão disponíveis; a ordem de inserção do banco será usada.",
            "The query contains an unsupported search condition.": "A consulta contém uma condição de pesquisa não compatível.",
            "Ratings are available only for Anime records.": "As avaliações estão disponíveis apenas para registros de anime.",
            "Episode counts apply only to Anime records.": "A condição de episódios se aplica apenas a registros de anime.",
            "Chapter counts apply only to Manga, Manhwa, and Manhua.": "A condição de capítulos se aplica apenas a mangá, manhwa e manhua.",
            "The query requests mutually exclusive statuses.": "A consulta solicita status incompatíveis.",
            "The rating conditions contradict each other.": "As condições de avaliação se contradizem.",
            "Specify a library title to compare with.": "Especifique um título da biblioteca para comparar.",
            "The start date must be on or before the end date.": "A data inicial deve ser anterior ou igual à data final.",
        },
        "id": {
            "Weekend runtime estimates are available only for Anime.": "Perkiraan durasi akhir pekan hanya tersedia untuk Anime.",
            "Reading statuses cannot be combined with an Anime-only category.": "Status membaca tidak dapat digabungkan dengan kategori khusus Anime.",
            "Watching statuses cannot be combined with a literature-only category.": "Status menonton tidak dapat digabungkan dengan kategori khusus literatur.",
            "Progress percentages must be between 0 and 100.": "Persentase progres harus antara 0 dan 100.",
            "Use valid ISO dates in YYYY-MM-DD format.": "Gunakan tanggal ISO yang valid dalam format YYYY-MM-DD.",
            "Added dates are unavailable; database insertion order is used.": "Tanggal penambahan tidak tersedia; urutan penyisipan basis data digunakan.",
            "The query contains an unsupported search condition.": "Kueri memuat kondisi pencarian yang tidak didukung.",
            "Ratings are available only for Anime records.": "Penilaian hanya tersedia untuk item Anime.",
            "Episode counts apply only to Anime records.": "Kondisi jumlah episode hanya berlaku untuk item Anime.",
            "Chapter counts apply only to Manga, Manhwa, and Manhua.": "Kondisi jumlah bab hanya berlaku untuk Manga, Manhwa, dan Manhua.",
            "The query requests mutually exclusive statuses.": "Kueri meminta status yang saling bertentangan.",
            "The rating conditions contradict each other.": "Kondisi penilaian saling bertentangan.",
            "Specify a library title to compare with.": "Tentukan judul koleksi untuk dibandingkan.",
            "The start date must be on or before the end date.": "Tanggal mulai harus sebelum atau sama dengan tanggal akhir.",
        },
        "ur": {
            "Weekend runtime estimates are available only for Anime.": "اختتامِ ہفتہ کے دورانیے کا اندازہ صرف اینیمے کے لیے دستیاب ہے۔",
            "Reading statuses cannot be combined with an Anime-only category.": "مطالعے کی حالت کو صرف اینیمے کی قسم کے ساتھ نہیں ملایا جا سکتا۔",
            "Watching statuses cannot be combined with a literature-only category.": "دیکھنے کی حالت کو صرف ادب کی قسم کے ساتھ نہیں ملایا جا سکتا۔",
            "Progress percentages must be between 0 and 100.": "پیش رفت کا فیصد 0 اور 100 کے درمیان ہونا چاہیے۔",
            "Use valid ISO dates in YYYY-MM-DD format.": "YYYY-MM-DD فارمیٹ میں درست ISO تاریخیں استعمال کریں۔",
            "Added dates are unavailable; database insertion order is used.": "اضافے کی تاریخیں دستیاب نہیں؛ ڈیٹابیس کی ترتیب استعمال کی جاتی ہے۔",
            "The query contains an unsupported search condition.": "استفسار میں غیر معاون تلاش کی شرط شامل ہے۔",
            "Ratings are available only for Anime records.": "درجہ بندی صرف اینیمے ریکارڈز کے لیے دستیاب ہے۔",
            "Episode counts apply only to Anime records.": "اقساط کی تعداد کی شرط صرف اینیمے ریکارڈز پر لاگو ہوتی ہے۔",
            "Chapter counts apply only to Manga, Manhwa, and Manhua.": "ابواب کی تعداد کی شرط صرف مانگا، مانهوا اور چینی مانگا پر لاگو ہوتی ہے۔",
            "The query requests mutually exclusive statuses.": "استفسار میں باہم متضاد حالتیں طلب کی گئی ہیں۔",
            "The rating conditions contradict each other.": "درجہ بندی کی شرائط ایک دوسرے سے متصادم ہیں۔",
            "Specify a library title to compare with.": "موازنہ کرنے کے لیے لائبریری کا عنوان بتائیں۔",
            "The start date must be on or before the end date.": "آغاز کی تاریخ اختتام کی تاریخ سے پہلے یا اسی دن ہونی چاہیے۔",
        },
    }
    _RADIAL_DASHBOARD_TRANSLATIONS = {
        "hi": {
            "Radial collection explorer": "रेडियल संग्रह एक्सप्लोरर",
            "Explore the saved collection through data-backed, drillable breakdowns.": "डेटा-आधारित विभाजनों के माध्यम से अपने संग्रह को विस्तार से देखें।",
            "Breakdown by": "विभाजन",
            "Rank titles by": "शीर्षकों का क्रम",
            "Back one level": "एक स्तर पीछे",
            "Reset exploration": "एक्सप्लोरेशन रीसेट करें",
            "Current exploration path": "वर्तमान एक्सप्लोरेशन पथ",
            "of selected records": "चयनित रिकॉर्ड में से",
            "Matching titles": "मिलते-जुलते शीर्षक",
            "titles in this scope": "शीर्षक इस दायरे में",
            "Segments may overlap; percentages are of the selected records.": "खंड ओवरलैप हो सकते हैं; प्रतिशत चयनित रिकॉर्ड के आधार पर हैं।",
            "Each selected record belongs to one segment.": "हर चयनित रिकॉर्ड एक खंड में आता है।",
            "No additional breakdowns are available for this selection.": "इस चयन के लिए कोई अतिरिक्त विभाजन उपलब्ध नहीं है।",
            "No titles match this selection.": "इस चयन से कोई शीर्षक मेल नहीं खाता।",
            "View Matching Titles": "मिलते-जुलते शीर्षक देखें",
            "The library query bridge is unavailable.": "लाइब्रेरी क्वेरी ब्रिज उपलब्ध नहीं है।",
            "Could not apply this query to the library.": "यह क्वेरी लाइब्रेरी पर लागू नहीं हो सकी।",
            "Showing": "दिखाए जा रहे हैं",
            "Rating": "रेटिंग",
            "Completion": "पूर्णता",
            "Studio": "स्टूडियो",
            "Author": "लेखक",
            "Artist": "कलाकार",
            "Activity": "गतिविधि",
            "Year": "वर्ष",
            "Tier": "स्तर",
            "Title A-Z": "शीर्षक A-Z",
            "Title Z-A": "शीर्षक Z-A",
            "Highest rating": "सबसे ऊँची रेटिंग",
            "Lowest rating": "सबसे कम रेटिंग",
            "Most progress": "सबसे अधिक प्रगति",
            "Least progress": "सबसे कम प्रगति",
            "Most recent activity": "सबसे हाल की गतिविधि",
            "Not rated": "रेटिंग नहीं",
            "Not favorite": "पसंदीदा नहीं",
            "Not applicable": "लागू नहीं",
            "Other": "अन्य",
            "0-2": "0-2",
            ">2-4": ">2-4",
            ">4-6": ">4-6",
            ">6-8": ">6-8",
            ">8-10": ">8-10",
        },
        "ja": {
            "Radial collection explorer": "放射状コレクション探索",
            "Explore the saved collection through data-backed, drillable breakdowns.": "保存済みコレクションを、データに基づく内訳で掘り下げます。",
            "Breakdown by": "内訳",
            "Rank titles by": "タイトルの並び替え",
            "Back one level": "1つ戻る",
            "Reset exploration": "探索をリセット",
            "Current exploration path": "現在の探索経路",
            "of selected records": "選択中の作品のうち",
            "Matching titles": "該当タイトル",
            "titles in this scope": "件（この範囲）",
            "Segments may overlap; percentages are of the selected records.": "セグメントは重複する場合があります。割合は選択中の作品数に対する値です。",
            "Each selected record belongs to one segment.": "各作品は1つのセグメントに分類されます。",
            "No additional breakdowns are available for this selection.": "この選択項目には追加の内訳がありません。",
            "No titles match this selection.": "この選択に一致するタイトルはありません。",
            "View Matching Titles": "一致するタイトルを表示",
            "The library query bridge is unavailable.": "ライブラリ検索ブリッジを利用できません。",
            "Could not apply this query to the library.": "この検索条件をライブラリに適用できませんでした。",
            "Showing": "表示中",
            "Rating": "評価",
            "Completion": "完了状況",
            "Studio": "制作会社",
            "Author": "作者",
            "Artist": "作画",
            "Activity": "活動",
            "Year": "年",
            "Tier": "ティア",
            "Title A-Z": "タイトル A-Z",
            "Title Z-A": "タイトル Z-A",
            "Highest rating": "評価が高い順",
            "Lowest rating": "評価が低い順",
            "Most progress": "進捗が多い順",
            "Least progress": "進捗が少ない順",
            "Most recent activity": "最近の活動順",
            "Not rated": "未評価",
            "Not favorite": "お気に入り以外",
            "Not applicable": "該当なし",
            "Other": "その他",
            "0-2": "0-2",
            ">2-4": ">2-4",
            ">4-6": ">4-6",
            ">6-8": ">6-8",
            ">8-10": ">8-10",
        },
        "ko": {
            "Radial collection explorer": "방사형 컬렉션 탐색기",
            "Explore the saved collection through data-backed, drillable breakdowns.": "데이터 기반 분류를 따라 저장된 컬렉션을 자세히 탐색합니다.",
            "Breakdown by": "분류 기준",
            "Rank titles by": "제목 정렬 기준",
            "Back one level": "한 단계 뒤로",
            "Reset exploration": "탐색 초기화",
            "Current exploration path": "현재 탐색 경로",
            "of selected records": "선택한 항목 중",
            "Matching titles": "일치하는 제목",
            "titles in this scope": "개 항목 (현재 범위)",
            "Segments may overlap; percentages are of the selected records.": "분류가 중복될 수 있으며 비율은 선택한 항목을 기준으로 합니다.",
            "Each selected record belongs to one segment.": "각 항목은 하나의 분류에만 포함됩니다.",
            "No additional breakdowns are available for this selection.": "이 선택 항목에는 추가 분류가 없습니다.",
            "No titles match this selection.": "이 선택과 일치하는 제목이 없습니다.",
            "View Matching Titles": "일치하는 제목 보기",
            "The library query bridge is unavailable.": "라이브러리 쿼리 브리지를 사용할 수 없습니다.",
            "Could not apply this query to the library.": "이 쿼리를 라이브러리에 적용하지 못했습니다.",
            "Showing": "표시 중",
            "Rating": "평점",
            "Completion": "완료 상태",
            "Studio": "제작사",
            "Author": "작가",
            "Artist": "그림 작가",
            "Activity": "활동",
            "Year": "연도",
            "Tier": "등급",
            "Title A-Z": "제목 A-Z",
            "Title Z-A": "제목 Z-A",
            "Highest rating": "평점 높은 순",
            "Lowest rating": "평점 낮은 순",
            "Most progress": "진행률 높은 순",
            "Least progress": "진행률 낮은 순",
            "Most recent activity": "최근 활동 순",
            "Not rated": "평가 없음",
            "Not favorite": "즐겨찾기 아님",
            "Not applicable": "해당 없음",
            "Other": "기타",
            "0-2": "0-2",
            ">2-4": ">2-4",
            ">4-6": ">4-6",
            ">6-8": ">6-8",
            ">8-10": ">8-10",
        },
        "zh-Hans": {
            "Radial collection explorer": "径向藏品探索",
            "Explore the saved collection through data-backed, drillable breakdowns.": "通过基于数据且可逐层查看的分类探索已保存的藏品。",
            "Breakdown by": "分类依据",
            "Rank titles by": "标题排序依据",
            "Back one level": "返回上一级",
            "Reset exploration": "重置探索",
            "Current exploration path": "当前探索路径",
            "of selected records": "占所选条目",
            "Matching titles": "匹配的标题",
            "titles in this scope": "个标题（当前范围）",
            "Segments may overlap; percentages are of the selected records.": "分类可能重叠；百分比以所选条目为基准。",
            "Each selected record belongs to one segment.": "每个条目仅属于一个分类。",
            "No additional breakdowns are available for this selection.": "此选择没有更多分类。",
            "No titles match this selection.": "没有标题符合此选择。",
            "View Matching Titles": "查看匹配标题",
            "The library query bridge is unavailable.": "无法使用图库查询桥接服务。",
            "Could not apply this query to the library.": "无法将此查询应用到图库。",
            "Showing": "正在显示",
            "Rating": "评分",
            "Completion": "完成状态",
            "Studio": "制作公司",
            "Author": "作者",
            "Artist": "画师",
            "Activity": "活动",
            "Year": "年份",
            "Tier": "等级",
            "Title A-Z": "标题 A-Z",
            "Title Z-A": "标题 Z-A",
            "Highest rating": "评分最高",
            "Lowest rating": "评分最低",
            "Most progress": "进度最多",
            "Least progress": "进度最少",
            "Most recent activity": "最近活动",
            "Not rated": "未评分",
            "Not favorite": "非收藏",
            "Not applicable": "不适用",
            "Other": "其他",
            "0-2": "0-2",
            ">2-4": ">2-4",
            ">4-6": ">4-6",
            ">6-8": ">6-8",
            ">8-10": ">8-10",
        },
        "es": {
            "Radial collection explorer": "Explorador radial de la colección",
            "Explore the saved collection through data-backed, drillable breakdowns.": "Explora la colección guardada mediante desgloses interactivos basados en datos.",
            "Breakdown by": "Desglosar por",
            "Rank titles by": "Ordenar títulos por",
            "Back one level": "Volver un nivel",
            "Reset exploration": "Restablecer exploración",
            "Current exploration path": "Ruta de exploración actual",
            "of selected records": "de los registros seleccionados",
            "Matching titles": "Títulos coincidentes",
            "titles in this scope": "títulos en este ámbito",
            "Segments may overlap; percentages are of the selected records.": "Los segmentos pueden solaparse; los porcentajes se calculan sobre los registros seleccionados.",
            "Each selected record belongs to one segment.": "Cada registro seleccionado pertenece a un segmento.",
            "No additional breakdowns are available for this selection.": "No hay más desgloses disponibles para esta selección.",
            "No titles match this selection.": "Ningún título coincide con esta selección.",
            "View Matching Titles": "Ver títulos coincidentes",
            "The library query bridge is unavailable.": "El puente de consultas de la biblioteca no está disponible.",
            "Could not apply this query to the library.": "No se pudo aplicar esta consulta a la biblioteca.",
            "Showing": "Mostrando",
            "Rating": "Valoración",
            "Completion": "Finalización",
            "Studio": "Estudio",
            "Author": "Autor",
            "Artist": "Artista",
            "Activity": "Actividad",
            "Year": "Año",
            "Tier": "Nivel",
            "Title A-Z": "Título A-Z",
            "Title Z-A": "Título Z-A",
            "Highest rating": "Valoración más alta",
            "Lowest rating": "Valoración más baja",
            "Most progress": "Mayor progreso",
            "Least progress": "Menor progreso",
            "Most recent activity": "Actividad más reciente",
            "Not rated": "Sin valorar",
            "Not favorite": "No favorito",
            "Not applicable": "No aplicable",
            "Other": "Otros",
            "0-2": "0-2",
            ">2-4": ">2-4",
            ">4-6": ">4-6",
            ">6-8": ">6-8",
            ">8-10": ">8-10",
        },
        "ar": {
            "Radial collection explorer": "مستكشف المجموعة الدائري",
            "Explore the saved collection through data-backed, drillable breakdowns.": "استكشف المجموعة المحفوظة عبر تقسيمات تفاعلية تستند إلى البيانات.",
            "Breakdown by": "التقسيم حسب",
            "Rank titles by": "ترتيب العناوين حسب",
            "Back one level": "العودة مستوى واحدًا",
            "Reset exploration": "إعادة ضبط الاستكشاف",
            "Current exploration path": "مسار الاستكشاف الحالي",
            "of selected records": "من السجلات المحددة",
            "Matching titles": "العناوين المطابقة",
            "titles in this scope": "عنوانًا في هذا النطاق",
            "Segments may overlap; percentages are of the selected records.": "قد تتداخل الشرائح؛ النسب محسوبة من السجلات المحددة.",
            "Each selected record belongs to one segment.": "ينتمي كل سجل محدد إلى شريحة واحدة.",
            "No additional breakdowns are available for this selection.": "لا توجد تقسيمات إضافية لهذا التحديد.",
            "No titles match this selection.": "لا توجد عناوين تطابق هذا التحديد.",
            "View Matching Titles": "عرض العناوين المطابقة",
            "The library query bridge is unavailable.": "جسر استعلام المكتبة غير متاح.",
            "Could not apply this query to the library.": "تعذر تطبيق هذا الاستعلام على المكتبة.",
            "Showing": "يعرض",
            "Rating": "التقييم",
            "Completion": "الإكمال",
            "Studio": "الاستوديو",
            "Author": "المؤلف",
            "Artist": "الرسام",
            "Activity": "النشاط",
            "Year": "السنة",
            "Tier": "الفئة",
            "Title A-Z": "العنوان A-Z",
            "Title Z-A": "العنوان Z-A",
            "Highest rating": "أعلى تقييم",
            "Lowest rating": "أدنى تقييم",
            "Most progress": "أكبر تقدم",
            "Least progress": "أقل تقدم",
            "Most recent activity": "أحدث نشاط",
            "Not rated": "غير مُقيّم",
            "Not favorite": "ليس مفضلاً",
            "Not applicable": "لا ينطبق",
            "Other": "أخرى",
            "0-2": "0-2",
            ">2-4": ">2-4",
            ">4-6": ">4-6",
            ">6-8": ">6-8",
            ">8-10": ">8-10",
        },
        "fr": {
            "Radial collection explorer": "Explorateur radial de la collection",
            "Explore the saved collection through data-backed, drillable breakdowns.": "Explorez la collection enregistrée grâce à des répartitions interactives fondées sur les données.",
            "Breakdown by": "Répartition par",
            "Rank titles by": "Classer les titres par",
            "Back one level": "Reculer d'un niveau",
            "Reset exploration": "Réinitialiser l'exploration",
            "Current exploration path": "Parcours d'exploration actuel",
            "of selected records": "des éléments sélectionnés",
            "Matching titles": "Titres correspondants",
            "titles in this scope": "titres dans ce périmètre",
            "Segments may overlap; percentages are of the selected records.": "Les segments peuvent se chevaucher ; les pourcentages portent sur les éléments sélectionnés.",
            "Each selected record belongs to one segment.": "Chaque élément sélectionné appartient à un seul segment.",
            "No additional breakdowns are available for this selection.": "Aucune autre répartition n'est disponible pour cette sélection.",
            "No titles match this selection.": "Aucun titre ne correspond à cette sélection.",
            "View Matching Titles": "Voir les titres correspondants",
            "The library query bridge is unavailable.": "Le pont de requête de la bibliothèque est indisponible.",
            "Could not apply this query to the library.": "Impossible d'appliquer cette requête à la bibliothèque.",
            "Showing": "Affichage de",
            "Rating": "Note",
            "Completion": "Achèvement",
            "Studio": "Studio",
            "Author": "Auteur",
            "Artist": "Illustrateur",
            "Activity": "Activité",
            "Year": "Année",
            "Tier": "Niveau",
            "Title A-Z": "Titre A-Z",
            "Title Z-A": "Titre Z-A",
            "Highest rating": "Note la plus élevée",
            "Lowest rating": "Note la plus basse",
            "Most progress": "Progression la plus avancée",
            "Least progress": "Progression la plus faible",
            "Most recent activity": "Activité la plus récente",
            "Not rated": "Non noté",
            "Not favorite": "Non favori",
            "Not applicable": "Sans objet",
            "Other": "Autre",
            "0-2": "0-2",
            ">2-4": ">2-4",
            ">4-6": ">4-6",
            ">6-8": ">6-8",
            ">8-10": ">8-10",
        },
        "bn": {
            "Radial collection explorer": "রেডিয়াল সংগ্রহ অনুসন্ধানকারী",
            "Explore the saved collection through data-backed, drillable breakdowns.": "ডেটাভিত্তিক বিভাজনের মাধ্যমে সংরক্ষিত সংগ্রহটি বিস্তারিতভাবে দেখুন।",
            "Breakdown by": "বিভাজনের ধরন",
            "Rank titles by": "শিরোনাম সাজান",
            "Back one level": "এক ধাপ পিছনে",
            "Reset exploration": "অনুসন্ধান রিসেট করুন",
            "Current exploration path": "বর্তমান অনুসন্ধানের পথ",
            "of selected records": "নির্বাচিত রেকর্ডের মধ্যে",
            "Matching titles": "মিলে যাওয়া শিরোনাম",
            "titles in this scope": "টি শিরোনাম এই পরিসরে",
            "Segments may overlap; percentages are of the selected records.": "বিভাগগুলোর মধ্যে মিল থাকতে পারে; শতাংশ নির্বাচিত রেকর্ডের ভিত্তিতে।",
            "Each selected record belongs to one segment.": "প্রতিটি নির্বাচিত রেকর্ড একটি বিভাগে থাকে।",
            "No additional breakdowns are available for this selection.": "এই নির্বাচনের জন্য আর কোনো বিভাজন নেই।",
            "No titles match this selection.": "এই নির্বাচনের সঙ্গে কোনো শিরোনাম মেলেনি।",
            "View Matching Titles": "মিলে যাওয়া শিরোনাম দেখুন",
            "The library query bridge is unavailable.": "লাইব্রেরি অনুসন্ধান ব্রিজটি উপলভ্য নয়।",
            "Could not apply this query to the library.": "লাইব্রেরিতে এই অনুসন্ধান প্রয়োগ করা যায়নি।",
            "Showing": "দেখানো হচ্ছে",
            "Rating": "রেটিং",
            "Completion": "সম্পূর্ণতা",
            "Studio": "স্টুডিও",
            "Author": "লেখক",
            "Artist": "শিল্পী",
            "Activity": "কার্যকলাপ",
            "Year": "বছর",
            "Tier": "স্তর",
            "Title A-Z": "শিরোনাম A-Z",
            "Title Z-A": "শিরোনাম Z-A",
            "Highest rating": "সর্বোচ্চ রেটিং",
            "Lowest rating": "সর্বনিম্ন রেটিং",
            "Most progress": "সবচেয়ে বেশি অগ্রগতি",
            "Least progress": "সবচেয়ে কম অগ্রগতি",
            "Most recent activity": "সাম্প্রতিক কার্যকলাপ",
            "Not rated": "রেটিং নেই",
            "Not favorite": "প্রিয় নয়",
            "Not applicable": "প্রযোজ্য নয়",
            "Other": "অন্যান্য",
            "0-2": "0-2",
            ">2-4": ">2-4",
            ">4-6": ">4-6",
            ">6-8": ">6-8",
            ">8-10": ">8-10",
        },
        "pt": {
            "Radial collection explorer": "Explorador radial da coleção",
            "Explore the saved collection through data-backed, drillable breakdowns.": "Explore a coleção salva por meio de divisões interativas baseadas em dados.",
            "Breakdown by": "Dividir por",
            "Rank titles by": "Ordenar títulos por",
            "Back one level": "Voltar um nível",
            "Reset exploration": "Redefinir exploração",
            "Current exploration path": "Caminho atual da exploração",
            "of selected records": "dos registros selecionados",
            "Matching titles": "Títulos correspondentes",
            "titles in this scope": "títulos neste escopo",
            "Segments may overlap; percentages are of the selected records.": "Os segmentos podem se sobrepor; as porcentagens são calculadas sobre os registros selecionados.",
            "Each selected record belongs to one segment.": "Cada registro selecionado pertence a um segmento.",
            "No additional breakdowns are available for this selection.": "Não há outras divisões disponíveis para esta seleção.",
            "No titles match this selection.": "Nenhum título corresponde a esta seleção.",
            "View Matching Titles": "Ver títulos correspondentes",
            "The library query bridge is unavailable.": "A ponte de consulta da biblioteca não está disponível.",
            "Could not apply this query to the library.": "Não foi possível aplicar esta consulta à biblioteca.",
            "Showing": "Exibindo",
            "Rating": "Nota",
            "Completion": "Conclusão",
            "Studio": "Estúdio",
            "Author": "Autor",
            "Artist": "Artista",
            "Activity": "Atividade",
            "Year": "Ano",
            "Tier": "Nível",
            "Title A-Z": "Título A-Z",
            "Title Z-A": "Título Z-A",
            "Highest rating": "Maior nota",
            "Lowest rating": "Menor nota",
            "Most progress": "Maior progresso",
            "Least progress": "Menor progresso",
            "Most recent activity": "Atividade mais recente",
            "Not rated": "Sem nota",
            "Not favorite": "Não favorito",
            "Not applicable": "Não aplicável",
            "Other": "Outros",
            "0-2": "0-2",
            ">2-4": ">2-4",
            ">4-6": ">4-6",
            ">6-8": ">6-8",
            ">8-10": ">8-10",
        },
        "id": {
            "Radial collection explorer": "Penjelajah koleksi radial",
            "Explore the saved collection through data-backed, drillable breakdowns.": "Jelajahi koleksi tersimpan melalui perincian interaktif berbasis data.",
            "Breakdown by": "Rincian berdasarkan",
            "Rank titles by": "Urutkan judul berdasarkan",
            "Back one level": "Kembali satu tingkat",
            "Reset exploration": "Atur ulang penjelajahan",
            "Current exploration path": "Jalur penjelajahan saat ini",
            "of selected records": "dari rekaman yang dipilih",
            "Matching titles": "Judul yang cocok",
            "titles in this scope": "judul dalam cakupan ini",
            "Segments may overlap; percentages are of the selected records.": "Segmen dapat tumpang tindih; persentase dihitung dari rekaman yang dipilih.",
            "Each selected record belongs to one segment.": "Setiap rekaman yang dipilih termasuk dalam satu segmen.",
            "No additional breakdowns are available for this selection.": "Tidak ada perincian tambahan untuk pilihan ini.",
            "No titles match this selection.": "Tidak ada judul yang cocok dengan pilihan ini.",
            "View Matching Titles": "Lihat judul yang cocok",
            "The library query bridge is unavailable.": "Jembatan kueri pustaka tidak tersedia.",
            "Could not apply this query to the library.": "Kueri ini tidak dapat diterapkan ke pustaka.",
            "Showing": "Menampilkan",
            "Rating": "Penilaian",
            "Completion": "Penyelesaian",
            "Studio": "Studio",
            "Author": "Penulis",
            "Artist": "Ilustrator",
            "Activity": "Aktivitas",
            "Year": "Tahun",
            "Tier": "Tingkat",
            "Title A-Z": "Judul A-Z",
            "Title Z-A": "Judul Z-A",
            "Highest rating": "Penilaian tertinggi",
            "Lowest rating": "Penilaian terendah",
            "Most progress": "Kemajuan terbanyak",
            "Least progress": "Kemajuan tersedikit",
            "Most recent activity": "Aktivitas terbaru",
            "Not rated": "Belum dinilai",
            "Not favorite": "Bukan favorit",
            "Not applicable": "Tidak berlaku",
            "Other": "Lainnya",
            "0-2": "0-2",
            ">2-4": ">2-4",
            ">4-6": ">4-6",
            ">6-8": ">6-8",
            ">8-10": ">8-10",
        },
        "ur": {
            "Radial collection explorer": "ریڈیل مجموعہ ایکسپلورر",
            "Explore the saved collection through data-backed, drillable breakdowns.": "ڈیٹا پر مبنی قابلِ توسیع تقسیم کے ذریعے محفوظ مجموعے کو دریافت کریں۔",
            "Breakdown by": "تقسیم کی بنیاد",
            "Rank titles by": "عنوانات کی ترتیب",
            "Back one level": "ایک سطح پیچھے",
            "Reset exploration": "دریافت دوبارہ ترتیب دیں",
            "Current exploration path": "موجودہ دریافت کا راستہ",
            "of selected records": "منتخب ریکارڈز میں سے",
            "Matching titles": "مطابق عنوانات",
            "titles in this scope": "عنوانات اس دائرے میں",
            "Segments may overlap; percentages are of the selected records.": "حصے ایک دوسرے سے مل سکتے ہیں؛ فیصد منتخب ریکارڈز کے مطابق ہیں۔",
            "Each selected record belongs to one segment.": "ہر منتخب ریکارڈ ایک حصے میں شامل ہے۔",
            "No additional breakdowns are available for this selection.": "اس انتخاب کے لیے مزید تقسیم دستیاب نہیں۔",
            "No titles match this selection.": "اس انتخاب سے کوئی عنوان مطابقت نہیں رکھتا۔",
            "View Matching Titles": "مطابق عنوانات دیکھیں",
            "The library query bridge is unavailable.": "لائبریری کوئری برج دستیاب نہیں۔",
            "Could not apply this query to the library.": "یہ کوئری لائبریری پر لاگو نہیں ہو سکی۔",
            "Showing": "دکھایا جا رہا ہے",
            "Rating": "درجہ بندی",
            "Completion": "تکمیل",
            "Studio": "اسٹوڈیو",
            "Author": "مصنف",
            "Artist": "مصوّر",
            "Activity": "سرگرمی",
            "Year": "سال",
            "Tier": "درجہ",
            "Title A-Z": "عنوان A-Z",
            "Title Z-A": "عنوان Z-A",
            "Highest rating": "سب سے اعلیٰ درجہ بندی",
            "Lowest rating": "سب سے کم درجہ بندی",
            "Most progress": "سب سے زیادہ پیش رفت",
            "Least progress": "سب سے کم پیش رفت",
            "Most recent activity": "حالیہ ترین سرگرمی",
            "Not rated": "بغیر درجہ بندی",
            "Not favorite": "پسندیدہ نہیں",
            "Not applicable": "لاگو نہیں",
            "Other": "دیگر",
            "0-2": "0-2",
            ">2-4": ">2-4",
            ">4-6": ">4-6",
            ">6-8": ">6-8",
            ">8-10": ">8-10",
        },
    }
    MACHINE_TRANSLATION_DRAFT_LOCALES = frozenset(_DASHBOARD_TRANSLATION_DRAFTS) - {"ja"}

    def __init__(self, app: Any | None = None) -> None:
        self._settings_service = SettingsService(app)
        self._lang = self.normalize_locale(self._settings_service.get("language.lang", "en"))

    @classmethod
    def normalize_locale(cls, locale: Any) -> str:
        """Normalize current and legacy language values to stable locale IDs."""
        value = str(locale or "").strip()
        if value in cls.LANGUAGE_LABELS:
            return value
        return cls._LEGACY_LOCALES.get(value, "en")

    @classmethod
    def get_catalog(cls, lang: str) -> dict[str, str]:
        """Return available UI translations for a locale; callers may fall back to English."""
        locale = cls.normalize_locale(lang)
        if locale == "en":
            source = (
                set(cls._UI_LOCALES.get("ja", {}))
                | set(cls._CORE_UI_LOCALES.get("ja", {}))
                | set(cls._DASHBOARD_DRAFT_KEYS)
                | set(cls._NATURAL_SEARCH_KEYS)
                | set(cls._NATURAL_SEARCH_EXTRA_TRANSLATIONS.get("ja", {}))
                | set(cls._RADIAL_DASHBOARD_TRANSLATIONS.get("ja", {}))
            )
            return {key: key for key in source}
        drafts = dict(zip(
            cls._DASHBOARD_DRAFT_KEYS,
            cls._DASHBOARD_TRANSLATION_DRAFTS.get(locale, ()),
        ))
        natural_search = dict(zip(
            cls._NATURAL_SEARCH_KEYS,
            cls._NATURAL_SEARCH_TRANSLATIONS.get(locale, ()),
        ))
        natural_search.update(cls._NATURAL_SEARCH_EXTRA_TRANSLATIONS.get(locale, {}))
        radial = cls._RADIAL_DASHBOARD_TRANSLATIONS.get(locale, {})
        return {
            **cls._CORE_UI_LOCALES.get(locale, {}),
            **cls._UI_LOCALES.get(locale, {}),
            **drafts,
            **natural_search,
            **radial,
        }

    @classmethod
    def get_missing_keys(cls, lang: str) -> list[str]:
        """List untranslated source strings; runtime fallback does not hide gaps."""
        locale = cls.normalize_locale(lang)
        if locale == "en":
            return []
        source_keys = (
            set(cls._UI_LOCALES.get("ja", {}))
            | set(cls._CORE_UI_LOCALES.get("ja", {}))
            | set(cls._DASHBOARD_DRAFT_KEYS)
            | set(cls._NATURAL_SEARCH_KEYS)
            | set(cls._NATURAL_SEARCH_EXTRA_TRANSLATIONS.get("ja", {}))
            | set(cls._RADIAL_DASHBOARD_TRANSLATIONS.get("ja", {}))
        )
        return sorted(source_keys - set(cls.get_catalog(locale)))

    @classmethod
    def check_catalogs(cls) -> dict[str, dict[str, list[str]]]:
        """Report catalog gaps, extras, empty values and placeholder mismatches."""
        import re

        source = (
            set(cls._UI_LOCALES.get("ja", {}))
            | set(cls._CORE_UI_LOCALES.get("ja", {}))
            | set(cls._DASHBOARD_DRAFT_KEYS)
            | set(cls._NATURAL_SEARCH_KEYS)
            | set(cls._NATURAL_SEARCH_EXTRA_TRANSLATIONS.get("ja", {}))
            | set(cls._RADIAL_DASHBOARD_TRANSLATIONS.get("ja", {}))
        )
        checks: dict[str, dict[str, list[str]]] = {}
        for locale in cls.SUPPORTED_LANGUAGES:
            catalog = cls.get_catalog(locale)
            missing = sorted(source - set(catalog))
            unused = sorted(set(catalog) - source)
            empty = sorted(key for key, value in catalog.items() if not value.strip())
            invalid_interpolation = []
            for key, value in catalog.items():
                if key not in source:
                    continue
                source_vars = set(re.findall(r"\{([A-Za-z_]\w*)\}", key))
                target_vars = set(re.findall(r"\{([A-Za-z_]\w*)\}", value))
                if source_vars != target_vars:
                    invalid_interpolation.append(key)
            checks[locale] = {
                "missing": missing,
                "unused": unused,
                "empty": empty,
                "invalid_interpolation": sorted(invalid_interpolation),
            }
        return checks

    @classmethod
    def is_rtl(cls, lang: str) -> bool:
        return cls.normalize_locale(lang) in cls.RTL_LANGUAGES

    def set_language(self, lang: str) -> None:
        self._lang = self.normalize_locale(lang)
        self._settings_service.set("language.lang", self._lang)

    def get(self, key: str, **kwargs) -> str:
        """Get a translated string."""
        locale = self.normalize_locale(self._lang)
        translations = self._LOCALES.get(locale, self._LOCALES["en"])
        translated_key = {
            "settings": "Settings",
            "save": "Save",
            "cancel": "Cancel",
            "delete": "Delete",
            "apply": "Apply",
            "search": "Search",
            "library": "Library",
            "notifications": "Notifications",
            "recommendations": "Recommendations",
            "language": "Language",
            "about": "About",
        }.get(key)
        text = (
            translations.get(key)
            or self._CORE_UI_LOCALES.get(locale, {}).get(translated_key, "")
            or self._LOCALES["en"].get(key, key)
        )
        # Simple placeholder replacement
        for k, v in kwargs.items():
            text = text.replace(f"{{{k}}}", str(v))
        return text
