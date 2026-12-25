"""Unit tests for LibraryBridge dashboard result caching."""

from __future__ import annotations

from unittest.mock import patch

from PySide6.QtCore import QObject

from animevault.models.anime import Anime
from animevault.ui.web_view import LibraryBridge


class _DummyOwner(QObject):
    def _on_web_selection_changed(self, _records):
        pass


def _sample_anime(item_id: int, title: str) -> Anime:
    return Anime(
        id=item_id,
        title=title,
        status="watching",
        episodes=12,
        episodes_watched=4,
        genres=["Action"],
        studios=["MAPPA"],
        media_type="TV",
    )


def test_dashboard_cache_hits_and_invalidates_on_mutations():
    owner = _DummyOwner()
    bridge = LibraryBridge(owner)
    bridge.replace_library([_sample_anime(1, "Frieren")])

    calls = []

    def fake_build(records, filters):
        calls.append((len(records), dict(filters)))
        return {"total": len(records), "updatedAt": f"call-{len(calls)}"}

    with patch("animevault.ui.dashboard_stats.build_dashboard", side_effect=fake_build):
        first = bridge.getDashboard("{}")
        second = bridge.getDashboard("{}")
        assert first == second
        assert len(calls) == 1

        # Distinct filters get distinct cache entries.
        bridge.getDashboard('{"media":"anime"}')
        assert len(calls) == 2

        # Library mutation invalidates cache.
        bridge.replace_library([_sample_anime(1, "Frieren"), _sample_anime(2, "Dandadan")])
        bridge.getDashboard("{}")
        assert len(calls) == 3

        # Explicit refresh invalidates cache.
        bridge.refreshDashboard()
        bridge.getDashboard("{}")
        assert len(calls) == 4
