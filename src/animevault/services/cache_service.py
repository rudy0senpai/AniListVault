"""Image cache management with LRU eviction for AnimeVault.

Manages the poster/image cache directory, enforces a configurable size
limit (in MB), and provides cache-clearing with storage reporting.
"""

from __future__ import annotations

import logging
import os
import threading
from pathlib import Path
from typing import Iterable, Optional

logger = logging.getLogger(__name__)

# Cache directory defaults to ~/.AnimeVault/cache/posters
CACHE_DIR = Path(__file__).resolve().parent.parent.parent / "backend" / "instance" / "cache" / "posters"
if os.environ.get("ANIMEVAULT_CACHE_DIR"):
    CACHE_DIR = Path(os.environ["ANIMEVAULT_CACHE_DIR"])
elif os.environ.get("APPDATA"):
    CACHE_DIR = Path(os.environ["APPDATA"]) / "AnimeVault" / "cache" / "posters"
else:
    CACHE_DIR = Path.home() / ".AnimeVault" / "cache" / "posters"

DEFAULT_MAX_SIZE_MB = 500  # 500 MB default
MIN_MAX_SIZE_MB = 100
MAX_MAX_SIZE_MB = 2000


def get_cache_dir() -> Path:
    """Return the cache directory, creating it if needed."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    return CACHE_DIR


class CacheService:
    """Image cache management with LRU eviction.

    Enforces a maximum cache size (in MB), evicts oldest files when the
    limit is exceeded, and provides cache-clearing with storage reporting.
    """

    def __init__(self, cache_dir: Path | None = None, max_size_mb: int = DEFAULT_MAX_SIZE_MB) -> None:
        self._cache_dir = cache_dir or get_cache_dir()
        self._lock = threading.Lock()
        self._max_size_bytes = max_size_mb * 1024 * 1024
        self._current_size = 0
        self._protected_paths: set[str] = set()
        self._load_cache_state()

    @staticmethod
    def _normalize_protected(paths: Iterable[str | Path] | None) -> set[str]:
        normalized: set[str] = set()
        if not paths:
            return normalized
        for raw in paths:
            if not raw:
                continue
            try:
                normalized.add(os.path.normcase(str(Path(raw).resolve())))
            except OSError:
                normalized.add(os.path.normcase(str(raw)))
        return normalized

    def set_protected_paths(self, paths: Iterable[str | Path]) -> None:
        """Register poster file paths referenced by owned library entries."""
        with self._lock:
            self._protected_paths = self._normalize_protected(paths)

    def _load_cache_state(self) -> None:
        """Load current cache state from disk."""
        if not self._cache_dir.is_dir():
            self._current_size = 0
            return
        total = 0
        for f in self._cache_dir.iterdir():
            if f.is_file():
                try:
                    total += f.stat().st_size
                except OSError:
                    pass
        self._current_size = total

    def set_max_size(self, max_mb: int) -> None:
        """Set the maximum cache size (in MB). Enforces the configured limit."""
        if not MIN_MAX_SIZE_MB <= max_mb <= MAX_MAX_SIZE_MB:
            logger.warning("Cache size %d MB out of range [%d, %d]; using %d",
                          max_mb, MIN_MAX_SIZE_MB, MAX_MAX_SIZE_MB, DEFAULT_MAX_SIZE_MB)
            max_mb = DEFAULT_MAX_SIZE_MB
        self._max_size_bytes = max_mb * 1024 * 1024
        self._enforce_limit()

    def current_size(self) -> int:
        """Return current cache size in bytes."""
        return self._current_size

    def current_size_mb(self) -> float:
        """Return current cache size in MB."""
        return self._current_size / (1024 * 1024)

    def enforce_limit(self, protected_paths: Iterable[str | Path] | None = None) -> tuple[int, int]:
        """Evict oldest unprotected files until size <= limit.

        Returns ``(evicted_count, freed_bytes)``. Files referenced by
        *protected_paths* (or registered via ``set_protected_paths``) are
        never evicted.
        """
        with self._lock:
            if not self._cache_dir.is_dir():
                self._current_size = 0
                return 0, 0
            protected = (
                self._normalize_protected(protected_paths)
                if protected_paths is not None
                else self._protected_paths
            )
            entries: list[tuple[float, int, Path, bool]] = []
            total = 0
            for f in self._cache_dir.iterdir():
                if not f.is_file():
                    continue
                try:
                    st = f.stat()
                    norm = os.path.normcase(str(f.resolve()))
                except OSError:
                    continue
                total += st.st_size
                last_used = max(st.st_mtime, st.st_atime)
                entries.append((last_used, st.st_size, f, norm in protected))

            self._current_size = total
            if self._current_size <= self._max_size_bytes:
                return 0, 0

            entries.sort(key=lambda item: item[0])
            evicted = 0
            freed = 0
            for _last_used, size, f, is_protected in entries:
                if self._current_size <= self._max_size_bytes:
                    break
                if is_protected:
                    continue
                try:
                    f.unlink()
                    self._current_size = max(0, self._current_size - size)
                    evicted += 1
                    freed += size
                except OSError:
                    pass
            logger.info(
                "Evicted %d cache file(s) (%.2f MB freed): %.2f MB used of %d MB",
                evicted,
                freed / (1024 * 1024),
                self.current_size_mb(),
                self._max_size_bytes / (1024 * 1024),
            )
            return evicted, freed

    def _enforce_limit(self) -> None:
        """Evict oldest unprotected files if over the configured limit."""
        self.enforce_limit()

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
            logger.info("Cache cleared (%d files removed)", count)
            return count

    def get_storage_freed(self) -> int:
        """Return approximate storage freed in bytes (current cache size)."""
        return self._current_size
