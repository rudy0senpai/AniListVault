"""Unit tests for CacheService LRU eviction and owned-poster protection."""

from __future__ import annotations

import os
from pathlib import Path

from animevault.services.cache_service import CacheService


def _write_blob(path: Path, size: int, mtime: float) -> Path:
    path.write_bytes(b"x" * size)
    os.utime(path, (mtime, mtime))
    return path


def test_evicts_oldest_unprotected_files_and_protects_owned_posters(tmp_path: Path):
    cache_dir = tmp_path / "posters"
    cache_dir.mkdir()
    owned = _write_blob(cache_dir / "owned.jpg", 400, 100.0)
    old_rec = _write_blob(cache_dir / "old_rec.jpg", 400, 200.0)
    new_rec = _write_blob(cache_dir / "new_rec.jpg", 400, 300.0)

    service = CacheService(cache_dir=cache_dir, max_size_mb=1)
    # Tight byte cap (800 bytes) for deterministic eviction testing.
    service._max_size_bytes = 800

    evicted, freed = service.enforce_limit(protected_paths=[owned])

    assert evicted == 1
    assert freed == 400
    assert owned.exists(), "Owned library poster must never be evicted"
    assert not old_rec.exists(), "Oldest unprotected file should be evicted first"
    assert new_rec.exists(), "Newer file should remain while within limit"
    assert service.current_size() == 800


def test_set_protected_paths_is_respected_by_enforce_limit(tmp_path: Path):
    cache_dir = tmp_path / "posters"
    cache_dir.mkdir()
    owned = _write_blob(cache_dir / "owned.jpg", 600, 10.0)
    temp = _write_blob(cache_dir / "temp.jpg", 600, 20.0)

    service = CacheService(cache_dir=cache_dir, max_size_mb=1)
    service._max_size_bytes = 500
    service.set_protected_paths([owned])

    evicted, freed = service.enforce_limit()

    assert evicted == 1
    assert freed == 600
    assert owned.exists()
    assert not temp.exists()
    assert service.current_size() == 600
