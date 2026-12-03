from __future__ import annotations

import json
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QObject

from animevault.models.anime import Anime
from animevault.models.literature import Literature
from animevault.ui.web_view import LibraryBridge, dashboard_records, to_card


@pytest.mark.parametrize("tier", ["SSS", "SS", "S", "A", "B", "C", "D", "E", "F"])
def test_anime_mapper_preserves_unicode_and_tier(tier, tmp_path):
    poster = tmp_path / "poster.jpg"
    poster.write_bytes(b"poster")
    record = Anime(
        id=23,
        title="長い作品名 · A Very Long Anime Title " * 8,
        title_ja="作品名",
        episodes=24,
        episodes_watched=9,
        tier=tier,
        favorite=True,
        media_type="TV",
        poster_path=str(poster),
        genres=["Drama"],
        studios=["Studio"],
    )

    card = to_card(record)

    assert card["id"] == "anime:23"
    assert card["mediaType"] == "anime"
    assert card["nativeTitle"] == "作品名"
    assert card["unit"] == "episodes"
    assert (card["total"], card["progress"], card["tier"]) == (24, 9, tier)
    assert card["cover"].startswith("file:/")
    assert "score" not in card
    assert "None" not in json.dumps(card, ensure_ascii=False)


def test_anime_unknown_total_and_missing_metadata_are_null_or_omitted():
    card = to_card(Anime(id=1, title="No total", episodes=0, episodes_watched=42))
    assert card.get("total") is None
    assert card["progress"] == 42
    assert "duration" not in card or card["duration"] not in ("None", "")
    assert card.get("cover") is None


@pytest.mark.parametrize("category", ["manga", "manhwa", "manhua"])
def test_literature_mapper_uses_chapters_and_category(category):
    record = Literature(
        id=8,
        title="웹툰 · 作品",
        category=category,
        chapters=0,
        chapters_read=42,
        volumes=7,
        volumes_read=3,
        authors=["Author"],
        serialization="Magazine",
        status="watching",
    )

    card = to_card(record)

    assert card["mediaType"] == category
    assert card["unit"] == "chapters"
    assert card.get("total") is None
    assert card["progress"] == 42
    assert card["volumes"] == 7
    assert card["authors"] == ["Author"]
    assert card["serialization"] == "Magazine"
    assert "studios" not in card
    assert "None" not in json.dumps(card, ensure_ascii=False)


def test_dashboard_adapter_preserves_anime_and_marks_invalid_literature_category_unknown(monkeypatch):
    anime = SimpleNamespace(
        id=5, title="Actual anime", media_type="TV", status="watching", tier="S",
        favorite=True, episodes_watched=3, episodes=12, genres=["Drama"], season_year=2001,
        score=8.5, first_watched="2024-01-01", last_watched="2024-01-02", completed_date=None,
    )
    legacy_literature = SimpleNamespace(
        id=9, title="Legacy row", category="anime", format="", status="planned", tier=None,
        favorite=False, chapters_read=0, chapters=0, genres=[], started_at="", first_read=None,
        last_read=None, completed_date=None,
    )
    monkeypatch.setattr(Anime, "all", classmethod(lambda cls: [anime]))
    monkeypatch.setattr(Literature, "all", classmethod(lambda cls: [legacy_literature]))

    records = dashboard_records()

    assert records[0]["media_type"] == "anime"
    assert records[0]["score"] == 8.5
    assert records[0]["progress"] == 3
    assert records[0]["year"] == 2001
    assert records[1]["media_type"] == "unknown"
    assert records[1]["score"] is None
    assert records[1]["year"] is None
    assert records[0]["studios"] == []
    assert records[1]["authors"] == []


class FakeOwner(QObject):
    def __init__(self):
        super().__init__()
        self.selected = []
        self.opened = []
        self.dashboard_query = None

    def _on_web_selection_changed(self, records):
        self.selected = records

    def _on_details(self, record):
        self.opened.append(record)

    def _apply_dashboard_filters(self, filters, ranking):
        self.dashboard_query = (filters, ranking)


def test_dashboard_adapter_preserves_studios_authors_and_artists():
    anime = Anime(id=70, title="Studio title", studios=["Studio A"])
    literature = Literature(
        id=71,
        title="Written title",
        category="manga",
        authors=["Writer"],
        artists=["Artist"],
    )

    records = dashboard_records([anime, literature])

    assert records[0]["studios"] == ["Studio A"]
    assert records[1]["authors"] == ["Writer"]
    assert records[1]["artists"] == ["Artist"]


def test_dashboard_bridge_uses_full_cache_and_applies_validated_library_query():
    owner = FakeOwner()
    anime = Anime(id=72, title="Anime", genres=["Action"])
    literature = Literature(id=73, title="Manga", category="manga", genres=["Action"])
    owner._media_cache = ([anime], [literature])
    bridge = LibraryBridge(owner)
    bridge.replace_library([anime])

    dashboard = json.loads(bridge.getDashboard("{}"))
    assert dashboard["kpis"]["total"] == 2
    assert dashboard["radial"]["allCount"] == 2

    result = json.loads(bridge.applyDashboardFilters(json.dumps({
        "filters": {"media": "manga", "genre": ["Action"]},
        "ranking": "title_asc",
    })))
    assert result == {"ok": True}
    assert owner.dashboard_query == (
        {"media": "manga", "genre": ["Action"]},
        "title_asc",
    )

    invalid = json.loads(bridge.applyDashboardFilters(json.dumps({
        "filters": {"media": ["anime"]},
        "ranking": "unsupported",
    })))
    assert invalid["ok"] is False

def test_bridge_returns_cached_library_and_routes_selection_and_open():
    owner = FakeOwner()
    bridge = LibraryBridge(owner)
    record = Anime(id=33, title="Bridge item", episodes=12)
    updates = []
    bridge.libraryChanged.connect(updates.append)

    bridge.replace_library([record])
    assert json.loads(bridge.getLibrary())[0]["id"] == "anime:33"
    bridge.setSelected("anime:33", True)
    assert owner.selected == [record]
    bridge.openRecord("anime:33")
    assert owner.opened == [record]
    assert json.loads(updates[-1])["type"] == "reset"


def test_bridge_pushes_poster_updates_incrementally(tmp_path):
    owner = FakeOwner()
    bridge = LibraryBridge(owner)
    record = Anime(id=34, title="Poster item", episodes=12)
    bridge.replace_library([record])
    poster = tmp_path / "poster.png"
    poster.write_bytes(b"poster")
    events = []
    bridge.libraryChanged.connect(events.append)

    bridge.update_poster(34, str(poster))

    event = json.loads(events[-1])
    assert event["type"] == "upsert"
    assert event["item"]["cover"].startswith("file:/")

def test_bridge_replace_library_uses_upsert_for_data_only_changes():
    owner = FakeOwner()
    bridge = LibraryBridge(owner)
    first = Anime(id=41, title="First bridge item", episodes=12)
    second = Anime(id=42, title="Second bridge item", episodes=24)
    events = []
    bridge.libraryChanged.connect(events.append)

    bridge.replace_library([first, second])
    assert json.loads(events[-1])["type"] == "reset"

    events.clear()
    first.title = "Updated first bridge item"
    bridge.replace_library([first, second])

    assert len(events) == 1
    event = json.loads(events[0])
    assert event["type"] == "upsert"
    assert event["item"]["id"] == "anime:41"
    assert event["item"]["title"] == "Updated first bridge item"

    cached = json.loads(bridge.getLibrary())
    assert [item["id"] for item in cached] == ["anime:41", "anime:42"]


def test_bridge_batches_multiple_card_updates_and_selection_changes():
    owner = FakeOwner()
    bridge = LibraryBridge(owner)
    first = Anime(id=43, title="First batch item", status="watching")
    second = Anime(id=44, title="Second batch item", status="watching")
    events = []
    bridge.libraryChanged.connect(events.append)

    bridge.replace_library([first, second])
    events.clear()
    first.status = "completed"
    second.status = "completed"
    bridge.replace_library([first, second])

    assert len(events) == 1
    update = json.loads(events[0])
    assert update["type"] == "upsert_many"
    assert {item["id"] for item in update["items"]} == {"anime:43", "anime:44"}

    bridge.setSelectedMany(json.dumps(["anime:43", "anime:44"]), True)
    assert {record.id for record in owner.selected} == {43, 44}
    assert json.loads(bridge.getSelectedIds()) == ["anime:43", "anime:44"]
    bridge.clearSelected()
    assert owner.selected == []


def test_bridge_replace_library_resets_when_membership_or_order_changes():
    owner = FakeOwner()
    bridge = LibraryBridge(owner)
    first = Anime(id=51, title="First item")
    second = Anime(id=52, title="Second item")
    events = []
    bridge.libraryChanged.connect(events.append)

    bridge.replace_library([first, second])
    events.clear()

    bridge.replace_library([second, first])
    assert json.loads(events[-1])["type"] == "reset"
    assert [item["id"] for item in json.loads(bridge.getLibrary())] == [
        "anime:52", "anime:51"
    ]

    events.clear()
    bridge.replace_library([second])
    assert json.loads(events[-1])["type"] == "reset"
    assert [item["id"] for item in json.loads(bridge.getLibrary())] == [
        "anime:52"
    ]


def test_bridge_update_record_rekeys_category_changes():
    owner = FakeOwner()
    bridge = LibraryBridge(owner)
    record = Literature(
        id=61,
        title="Category-changing literature",
        category="manga",
        chapters=20,
    )
    events = []
    bridge.libraryChanged.connect(events.append)

    bridge.replace_library([record])
    events.clear()

    record.category = "manhwa"
    bridge.update_record(record)

    assert json.loads(events[-1])["type"] == "reset"
    assert [item["id"] for item in json.loads(bridge.getLibrary())] == [
        "manhwa:61"
    ]
    assert list(bridge._records) == ["manhwa:61"]
