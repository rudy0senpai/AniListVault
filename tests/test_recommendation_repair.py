"""Comprehensive tests for the repaired AniListVault recommendation subsystem."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

import pytest

from animevault.models.anime import Anime, STATUS_COMPLETED, STATUS_PLAN_TO_WATCH, STATUS_WATCHING
from animevault.models.literature import Literature
from animevault.services.feedback_store import FeedbackStore
from animevault.services.library_adapter import library_to_rows, owned_provider_ids, row_from_anime
from animevault.services.recommendations import anime_recommender as rec
from animevault.services.recommender_service import RecService, normalize_mode


def _sample_candidate(cid: int, *, mal_id: int | None = None, title: str = "Candidate", tags=None,
                      studios=None, score: float = 8.4, members: int = 120000, votes: int = 40000,
                      airing: bool = False) -> dict:
    return {
        "id": cid,
        "malId": mal_id,
        "title": title,
        "titleJp": f"{title} JP",
        "img": f"https://img.example/{cid}.jpg",
        "score": score,
        "votes": votes,
        "members": members,
        "type": "TV",
        "episodes": 12,
        "status": "Currently Airing" if airing else "Finished Airing",
        "airing": airing,
        "year": 2023,
        "rating": "",
        "tags": tags or ["Action", "Drama"],
        "studios": studios or ["Madhouse"],
        "synopsis": f"Synopsis for {title}.",
        "url": f"https://anilist.co/anime/{cid}",
    }


class _FakeClient:
    def __init__(self, pool_items: list[dict], *, fail: bool = False) -> None:
        self._items = pool_items
        self._fail = fail
        self.requests = 1

    def genre_map(self):
        if self._fail:
            raise RuntimeError("Could not reach AniList: offline")
        return {"action": "g:Action", "drama": "g:Drama", "sci-fi": "g:Sci-Fi", "mystery": "g:Mystery"}

    def search(self, **_kwargs):
        if self._fail:
            raise RuntimeError("Could not reach AniList: offline")
        return list(self._items)

    def top(self, page=1):
        return self.search(page=page)

    def season_now(self):
        return [c for c in self._items if c.get("airing")]

    def recommendations_of(self, _mid):
        return []

    def anime(self, mid):
        return next((c for c in self._items if c["id"] == mid), None)

    def resolve(self, _title):
        return None


# ── A & B: Imports and library_adapter ───────────────────────────────────────

def test_library_adapter_reads_three_anime_and_excludes_literature(migrated_database):
    a1 = Anime.create(
        title="Steins;Gate",
        title_ja="シュタインズ・ゲート",
        episodes=24,
        status=STATUS_COMPLETED,
        tier="SSS",
        genres=["Sci-Fi", "Thriller"],
        studios=["White Fox"],
        media_type="TV",
        season_year=2011,
        anilist_id=9253,
        mal_id=9253,
        poster_url="https://img.example/sg.jpg",
    )
    a2 = Anime.create(
        title="Frieren",
        episodes=28,
        status=STATUS_WATCHING,
        tier="SS",
        genres=["Adventure", "Fantasy"],
        studios=["Madhouse"],
        media_type="TV",
        season_year=2023,
        anilist_id=154587,
        mal_id=52991,
    )
    a3 = Anime.create(
        title="Null Meta Show",
        episodes=0,
        status=STATUS_PLAN_TO_WATCH,
        anilist_id=None,
        mal_id=None,
    )
    lit = Literature.create(
        title="Berserk",
        category="manga",
        status=STATUS_WATCHING,
        anilist_id=30002,
        mal_id=2,
    )

    records = [a1, a2, a3, lit]
    rows = library_to_rows(records)
    assert len(rows) == 3
    assert [r["title"] for r in rows] == ["Steins;Gate", "Frieren", "Null Meta Show"]

    frieren = rows[1]
    assert frieren["anilist_id"] == 154587
    assert frieren["mal_id"] == 52991
    assert frieren["anilist_id"] != frieren["mal_id"]

    null_row = rows[2]
    assert null_row["genres"] == []
    assert null_row["studios"] == []
    assert null_row["anilist_id"] is None
    assert null_row["mal_id"] is None

    assert row_from_anime(lit) is None
    assert row_from_anime({"title": "Solo Leveling", "category": "manhwa", "anilist_id": 105398}) is None

    owned = owned_provider_ids(records)
    assert owned["anilist"] == {9253, 154587}
    assert owned["mal"] == {9253, 52991}


# ── C: FeedbackStore & RecService ────────────────────────────────────────────

def test_feedback_store_persistence_and_malformed_recovery(tmp_path):
    state_dir = tmp_path / "rec_state"
    store = FeedbackStore(state_dir)

    # Malformed file should not crash
    store.state_path.write_text("{not valid json", encoding="utf-8")
    assert store.load_feedback() == {"liked": {}, "disliked": {}, "hidden": {}}

    cand_like = _sample_candidate(101, mal_id=201, title="Liked Show")
    cand_dislike = _sample_candidate(102, mal_id=202, title="Disliked Show")
    store.update_pool(pool=[cand_like, cand_dislike], sig="sig1", meta={}, shuffle=0)

    assert store.record_feedback("like", 101)
    assert store.record_feedback("dislike", 102)
    assert store.record_feedback("hide", 103)

    # Reload from disk in a fresh instance
    store2 = FeedbackStore(state_dir)
    fb = store2.load_feedback()
    assert "101" in fb["liked"]
    assert "102" in fb["disliked"]
    assert "103" in fb["hidden"]

    # Refreshing pool preserves feedback
    store2.update_pool(pool=[cand_like, cand_dislike], sig="sig2", meta={}, shuffle=1)
    fb_after = store2.load_feedback()
    assert "101" in fb_after["liked"]
    assert "102" in fb_after["disliked"]
    assert "103" in fb_after["hidden"]

    # Reset clears feedback but keeps pool
    store2.reset_feedback()
    st_after = store2.load_state()
    assert st_after["feedback"] == {"liked": {}, "disliked": {}, "hidden": {}}
    assert len(st_after["pool"]) == 2


def test_recommender_service_modes_exclusions_and_offline_cache(tmp_path):
    pool = [
        _sample_candidate(1001, mal_id=5001, title="Owned By AniList", tags=["Sci-Fi", "Drama"]),
        _sample_candidate(1002, mal_id=5002, title="Owned By MAL", tags=["Sci-Fi", "Drama"]),
        _sample_candidate(1003, mal_id=5003, title="Steins;Gate", tags=["Sci-Fi", "Thriller"]),
        _sample_candidate(1004, mal_id=5004, title="Mainstream Hit", tags=["Sci-Fi", "Drama"], score=8.6, members=900000, votes=400000),
        _sample_candidate(1005, mal_id=5005, title="Hidden Gem", tags=["Sci-Fi", "Drama"], score=8.6, members=18000, votes=6000),
        _sample_candidate(1006, mal_id=5006, title="Mid Popularity", tags=["Sci-Fi", "Action"], score=8.1, members=140000, votes=50000),
    ]
    library = [
        {
            "title": "Steins;Gate",
            "anilist_id": 1001,  # matches Owned By AniList
            "mal_id": 5002,      # matches Owned By MAL
            "genres": ["Sci-Fi", "Thriller", "Drama"],
            "studios": ["White Fox"],
            "media_type": "TV",
            "status": "completed",
            "tier": "SSS",
            "season_year": 2011,
            "episodes": 24,
        }
    ]

    state_dir = tmp_path / "service_state"
    svc = RecService(state_dir, lambda: library, client_factory=lambda _c: _FakeClient(pool))

    res_bal = svc.run("balanced", force=True)
    assert res_bal["mode"] == "balanced"
    assert res_bal["fetched"] is True
    returned_ids = {item["id"] for item in res_bal["items"]}
    # Owned by AniList ID (1001), MAL ID (1002), and normalized title (1003) are all excluded
    assert returned_ids == {1004, 1005, 1006}

    # Check card schema
    card = res_bal["items"][0]
    for key in ("id", "malId", "title", "titleJp", "img", "score", "type", "episodes",
                "year", "tags", "studios", "synopsis", "url", "match", "reasons", "airing", "status"):
        assert key in card

    # Safe vs Discover ranking order differs
    res_safe = svc.run("safe")
    res_disc = svc.run("discover")
    assert res_safe["items"][0]["id"] == 1004  # Mainstream Hit
    assert res_disc["items"][0]["id"] == 1005  # Hidden Gem

    # Unknown mode raises instead of silently using balanced
    with pytest.raises(ValueError):
        normalize_mode("unknown_mode")

    # API unavailable with cached pool still works
    svc_offline_cached = RecService(state_dir, lambda: library, client_factory=lambda _c: _FakeClient([], fail=True))
    res_cached = svc_offline_cached.run("balanced", force=True)
    assert len(res_cached["items"]) == 3

    # API unavailable without cache raises RuntimeError
    svc_offline_empty = RecService(tmp_path / "empty_state", lambda: library, client_factory=lambda _c: _FakeClient([], fail=True))
    with pytest.raises(RuntimeError, match="offline"):
        svc_offline_empty.run("balanced", force=True)

    # Empty library works without crashing
    svc_empty_lib = RecService(tmp_path / "empty_lib_state", lambda: [], client_factory=lambda _c: _FakeClient(pool))
    res_empty_lib = svc_empty_lib.run("balanced", force=True)
    assert res_empty_lib["profile"]["size"] == 0
    assert len(res_empty_lib["items"]) > 0


# ── D: Qt RecommendationsWindow & WebChannel ─────────────────────────────────

def _qt_app():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def test_recommendations_window_webchannel_and_missing_dist(tmp_path, monkeypatch):
    from PySide6.QtCore import QEventLoop, QTimer
    import animevault.ui.recommendations_window as rw

    qapp = _qt_app()

    assert rw.DIST.exists(), f"Expected built frontend at {rw.DIST}"

    pool = [_sample_candidate(2001, mal_id=6001, title="Test Pick")]
    monkeypatch.setattr(
        rw.RecService,
        "run",
        lambda self, mode="balanced", limit=60, force=False, progress=None: {
            "mode": mode,
            "fetched": True,
            "updatedAt": "2026-11-29T12:00:00",
            "profile": {"size": 1, "rated": 1, "mean": 9.0, "topTags": ["Action"], "avoidTags": []},
            "items": pool,
        },
    )

    win = rw.RecommendationsWindow(lambda: [], tmp_path / "qt_state")
    missing = win.bridge.validate_contract(
        ["load", "feedback", "addToLibrary", "resolvePoster", "openExternal", "closeWindow"],
        ["progress", "result", "error", "posterReady", "addRequested", "closeRequested"],
    )
    assert missing == []
    assert win.channel.registeredObjects().get("recs") is win.bridge

    loaded = []
    load_loop = QEventLoop()
    timeout = QTimer()
    timeout.setSingleShot(True)

    def on_load_finished(ok):
        loaded.append(ok)
        if load_loop.isRunning():
            load_loop.quit()

    win.view.loadFinished.connect(on_load_finished)
    timeout.timeout.connect(load_loop.quit)
    win.show()
    qapp.processEvents()

    # WebEngine startup can be slow on a cold/offscreen test process.
    # Wait for the actual completion signal, with a bounded timeout.
    if not loaded:
        timeout.start(15000)
        load_loop.exec()
        timeout.stop()

    assert loaded == [True], (
        f"Recommendations frontend did not load successfully within 15s: "
        f"results={loaded}, url={win.view.url().toString()}"
    )
    win.close()
    qapp.processEvents()

    # Missing dist shows informative HTML instead of crashing
    monkeypatch.setattr(rw, "DIST", tmp_path / "nonexistent" / "index.html")
    win_missing = rw.RecommendationsWindow(lambda: [], tmp_path / "qt_state2")
    assert win_missing is not None
    win_missing.close()


# ── E & F: MainWindow Plan to Watch & Regression ─────────────────────────────

def test_mainwindow_plan_to_watch_and_reuse(migrated_database, tmp_path):
    from PySide6.QtCore import QSettings
    from animevault.ui.main_window import MainWindow

    _qt_app()

    QSettings.setDefaultFormat(QSettings.Format.IniFormat)
    QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, str(tmp_path))
    QSettings("AnimeVault", "AnimeVault").clear()

    win = MainWindow()
    win._show_recommendations()
    first = win._recommendation_window
    assert first is not None
    win._show_recommendations()
    assert win._recommendation_window is first

    cand = _sample_candidate(3001, mal_id=7001, title="Vinland Saga", tags=["Action", "Drama"], studios=["Wit Studio"])
    created = win.add_planned_from_json(json.dumps(cand))
    assert created is not None
    assert created.status == STATUS_PLAN_TO_WATCH
    assert created.anilist_id == 3001
    assert created.mal_id == 7001
    assert created.poster_url == cand["img"]

    # Duplicate checks: by AniList ID, by MAL ID, and by title
    assert win.add_planned_from_json(json.dumps(cand)) is None
    assert win.add_planned_from_json(json.dumps({**cand, "id": 999999, "title": "Different Title"})) is None
    assert win.add_planned_from_json(json.dumps({**cand, "id": 888888, "malId": 888888})) is None
    assert len(Anime.all()) == 1

    first.close()
    win.close()


def test_poster_priority_and_local_cache(tmp_path, monkeypatch):
    import animevault.services.poster as poster_mod
    import animevault.services.recommender_service as rs

    monkeypatch.setattr(poster_mod, "_POSTERS_DIR", tmp_path / "posters")
    monkeypatch.setattr(rs, "get_poster_path_for_url", poster_mod.get_poster_path_for_url)

    slimmed = rec.slim({
        "id": 9253,
        "idMal": 9253,
        "title": {"english": "Steins;Gate", "romaji": "Steins;Gate"},
        "coverImage": {
            "extraLarge": "https://img.example/xl.jpg",
            "large": "https://img.example/lg.jpg",
        },
        "averageScore": 91,
        "popularity": 500000,
        "format": "TV",
        "episodes": 24,
        "status": "FINISHED",
        "seasonYear": 2011,
        "genres": ["Sci-Fi"],
        "tags": [],
        "studios": {"nodes": [{"name": "White Fox"}]},
        "isAdult": False,
        "description": "Test",
    })
    assert slimmed["img"] == "https://img.example/xl.jpg"
    assert slimmed["imgFallback"] == "https://img.example/lg.jpg"

    fake_jpg = b"\xff\xd8\xff\xe0" + b"0" * 600
    cached_path = poster_mod.get_poster_path_for_url("https://img.example/xl.jpg")
    cached_path.parent.mkdir(parents=True, exist_ok=True)
    cached_path.write_bytes(fake_jpg)

    svc = RecService(tmp_path / "state", lambda: [])
    svc.store.update_pool(pool=[slimmed], sig="s", meta={}, shuffle=0)
    uri = svc.resolve_poster(9253)
    assert uri.startswith("file:///")
    assert Path(cached_path).name in uri

