import json
from datetime import datetime

from animevault.ui.dashboard_stats import build_dashboard, filter_dashboard_records

NOW = datetime(2026, 12, 7, 12, 0, 0)


def anime(**overrides):
    record = {
        "id": "anime:1",
        "title": "Anime One",
        "media_type": "anime",
        "status": "completed",
        "year": 2020,
        "progress": 12,
        "total": 12,
        "tier": "A",
        "score": 8.5,
        "favorite": False,
        "duration": 24,
        "season": "Winter",
        "season_year": 2020,
        "rewatches": 1,
        "genres": ["Action", "Drama"],
        "studios": ["Studio A"],
        "anilist_id": 101,
        "mal_id": 202,
        "kitsu_id": "k1",
        "poster_present": True,
        "description_present": True,
        "release_date": True,
        "first_date": "2026-12-01",
        "last_date": "2026-12-07",
        "completed_date": "2026-12-07",
        "origin": None,
        "origin_country": None,
        "source_provider": "AniList",
        "pub_status": "finished",
        "airing_status": "finished",
    }
    record.update(overrides)
    return record


def book(**overrides):
    record = {
        "id": "manga:1",
        "title": "Manga One",
        "media_type": "manga",
        "status": "completed",
        "year": 2021,
        "progress": 40,
        "total": 40,
        "tier": "S",
        "score": None,
        "favorite": True,
        "duration": 0,
        "season": None,
        "season_year": None,
        "rewatches": 0,
        "genres": ["Comedy"],
        "authors": ["Author A"],
        "artists": [],
        "poster_present": True,
        "description_present": True,
        "release_date": True,
        "first_date": "2026-11-01",
        "last_date": "2026-12-01",
        "completed_date": "2026-12-01",
        "origin": "JP",
        "origin_country": "JP",
        "source_provider": "MangaDex",
        "anilist_id": 102,
        "mal_id": 203,
        "kitsu_id": "k2",
        "pub_status": "finished",
        "airing_status": "finished",
        "volumes_read": 0,
    }
    record.update(overrides)
    return record


def test_reference_metrics_cover_mixed_collection():
    rows = [
        anime(),
        book(),
        book(id="manhwa:2", title="Manhwa One", media_type="manhwa", tier="SS", origin="KR",
             source_provider="Kitsu", progress=20, total=100, status="watching",
             genres=["Action"], authors=["Writer B"], completed_date=None, last_date="2026-12-05",
             pub_status="ongoing"),
        book(id="manhua:3", title="Manhua One", media_type="manhua", tier="F", origin="CN",
             source_provider="Import", progress=0, total=80, status="planned",
             genres=["Drama"], authors=["Writer C"], completed_date=None, last_date=None,
             pub_status="planned"),
    ]
    data = build_dashboard(rows, now=NOW)

    assert data["kpis"]["total"] == 4
    assert data["mediaCounts"] == [
        {"key": "anime", "label": "Anime", "count": 1},
        {"key": "manga", "label": "Manga", "count": 1},
        {"key": "manhwa", "label": "Manhwa", "count": 1},
        {"key": "manhua", "label": "Manhua", "count": 1},
    ]
    assert data["statusCounts"] == [
        {"key": "planned", "label": "Plan to Watch", "count": 1},
        {"key": "hold", "label": "On Hold", "count": 0},
        {"key": "done", "label": "Completed", "count": 2},
        {"key": "dropped", "label": "Dropped", "count": 0},
        {"key": "active", "label": "Watching", "count": 1},
    ]
    assert sum(tier["count"] for tier in data["tiersAll"]) == 4
    assert len(data["tiersAll"]) == 9
    assert data["studios"] == [{"label": "Studio A", "count": 1}]
    assert data["seasons"][0] == {"key": "winter", "label": "Winter", "count": 1}
    assert data["progressBuckets"]["known"] == 4
    assert data["progressBuckets"]["unknown"] == 0
    assert data["marathons"]["anime"][0]["title"] == "Anime One"
    assert len(data["marathons"]["reading"]) == 3
    assert data["marathons"]["reading"][0]["chapters"] == 100
    assert {"key": "JP", "label": "JP", "count": 1} in data["origins"]["items"]
    assert data["origins"]["missing"] == 0
    assert {item["key"] for item in data["sourceProviders"]["items"]} >= {"AniList", "MangaDex", "Kitsu", "Import"}
    assert data["rewatches"][0]["count"] == 3
    assert data["runtimes"]["total"] == 1
    assert data["runtimes"]["unknown"] == 0
    assert data["lifecycle"]["animeFinished"] == 1
    assert data["lifecycle"]["printCompleted"] == 1
    assert data["lifecycle"]["printOngoing"] == 1
    assert len(data["dbCoverage"]) == 8
    assert data["roiTitles"][0]["units"] == 100
    assert data["genreCooccurrence"]
    assert data["genreTier"][0]["label"] == "Action"
    assert data["genreTier"][0]["count"] == 2
    assert data["decadeBreakdown"]
    assert data["dna"]["scores"] and data["dna"]["archetype"]
    assert data["burnbacklog"] == 1
    assert data["burndown"]["units"] == 80
    assert data["burndown"]["daysAtDefault"] == 6
    assert len(data["velocityHeatmap"]["weeks"]) == 12


def test_reference_metrics_media_collections():
    makers = {
        "anime": lambda **overrides: anime(id="anime:1", **overrides),
        "manga": lambda **overrides: book(id="manga:1", **overrides),
        "manhwa": lambda **overrides: book(id="manhwa:1", media_type="manhwa", **overrides),
        "manhua": lambda **overrides: book(id="manhua:1", media_type="manhua", **overrides),
    }
    for media, maker in makers.items():
        rows = [maker(progress=3, total=10)]
        data = build_dashboard(rows, filters={"media": media}, now=NOW)
        assert data["kpis"]["total"] == 1, media
        assert [item["key"] for item in data["mediaCounts"] if item["count"]] == [media], media
        if media == "anime":
            assert data["watchHours"]["tracked"] == 1
            assert data["runtimes"]["total"] == 1
            assert data["marathons"]["anime"][0]["title"] == "Anime One"
            assert data["lifecycle"]["animeTotal"] == 1
            assert data["lifecycle"]["printTotal"] == 0
        else:
            assert data["runtimes"]["total"] == 0
            assert data["marathons"]["anime"] == []
            assert data["lifecycle"]["animeTotal"] == 0
            assert data["lifecycle"]["printTotal"] == 1
            assert data["origins"]["missing"] == 0


def test_reference_metrics_empty_collection():
    data = build_dashboard([], now=NOW)
    assert data["kpis"]["total"] == 0
    assert all(item["count"] == 0 for item in data["mediaCounts"])
    assert all(item["count"] == 0 for item in data["statusCounts"][:5])
    assert all(item["count"] == 0 for item in data["tiersAll"])
    assert data["progressBuckets"]["known"] == 0
    assert data["progressBuckets"]["unknown"] == 0
    assert data["marathons"] == {"anime": [], "reading": []}
    assert data["dna"]["scores"] == []
    assert data["dna"]["archetype"] == "EMPTY VAULT"
    assert data["burnbacklog"] == 0
    assert data["burndown"]["units"] == 0
    assert len(data["velocityHeatmap"]["weeks"]) == 12
    assert all(item["count"] == 0 for item in data["dbCoverage"])
    assert data["lifecycle"]["animeTotal"] == 0
    assert data["lifecycle"]["printTotal"] == 0


def test_reference_metrics_missing_metadata_is_explicit():
    rows = [
        {"id": "1", "title": "No Year", "media_type": "anime", "status": "completed",
         "progress": 0, "total": 0, "tier": None, "duration": 0, "genres": [], "studios": [],
         "poster_present": False, "description_present": False, "release_date": False},
        {"id": "2", "title": "No Meta", "media_type": "manga", "status": "watching",
         "progress": 3, "total": 0, "tier": None, "genres": [], "authors": [],
         "origin": "", "source_provider": "", "poster_present": False,
         "description_present": False, "release_date": False},
    ]
    data = build_dashboard(rows, now=NOW)
    assert data["runtimes"]["total"] == 0
    assert data["runtimes"]["unknown"] == 1
    assert data["origins"]["missing"] == 1
    assert data["sourceProviders"]["missing"] == 2
    assert data["decadeBreakdown"] == []
    assert all(item["count"] == 0 for item in data["dbCoverage"])
    assert data["progressBuckets"]["unknown"] == 2
    assert len(data["dna"]["scores"]) == 6
    assert data["dna"]["archetype"]


def test_reference_metrics_zero_complete_and_missing_progress_totals():
    rows = [
        {"id": "a", "media_type": "anime", "status": "planned", "progress": 0, "total": 0, "tier": None},
        {"id": "b", "media_type": "anime", "status": "active", "progress": 0, "total": 10, "tier": None},
        {"id": "c", "media_type": "anime", "status": "active", "progress": 5, "total": 10, "tier": None},
        {"id": "d", "media_type": "anime", "status": "completed", "progress": 10, "total": 10, "tier": None},
    ]
    data = build_dashboard(rows, now=NOW)
    buckets = {bucket["label"]: bucket["count"] for bucket in data["progressBuckets"]["buckets"]}
    assert buckets["0%"] == 1
    assert buckets["26–50%"] == 1
    assert buckets["100%"] == 1
    assert data["progressBuckets"]["unknown"] == 1
    assert data["kpis"]["progressPercent"] == 50.0


def test_reference_metrics_query_filter():
    rows = [
        anime(title="Star Action", genres=["Action"], studios=["Impact Studio"]),
        book(title="Quiet Drama", genres=["Drama"], authors=["Pen"]),
    ]
    for query, expected in [
        ("action", 1),
        ("impact", 1),
        ("pen", 1),
        ("quiet", 1),
        ("missing-title", 0),
    ]:
        data = build_dashboard(rows, filters={"query": query}, now=NOW)
        assert data["kpis"]["total"] == expected, query
    assert {row["id"] for row in filter_dashboard_records(rows, {"query": "star"})} == {"anime:1"}


def test_reference_metrics_velocity_uses_recorded_dates():
    rows = [
        {"id": "1", "title": "One", "media_type": "anime", "status": "completed", "last_date": "2026-12-07",
         "first_date": None, "completed_date": None, "progress": 1, "total": 1},
        {"id": "2", "title": "Two", "media_type": "anime", "status": "completed", "last_date": "2026-12-06",
         "first_date": None, "completed_date": None, "progress": 1, "total": 1},
        {"id": "3", "title": "Three", "media_type": "anime", "status": "completed", "last_date": "2026-11-27",
         "first_date": None, "completed_date": None, "progress": 1, "total": 1},
    ]
    data = build_dashboard(rows, now=NOW)
    heatmap = data["velocityHeatmap"]
    assert heatmap["today"] == 1
    assert heatmap["lastActive"] == "2026-12-07"
    assert heatmap["streak"] >= 2
    assert heatmap["longestStreak"] >= 2
    assert {event["title"] for event in data["activityFeed"]} >= {"One", "Two", "Three"}
    assert sum(data["activitySpark"]["values"]) == 3


def test_reference_metrics_burndown_uses_backlog_totals():
    rows = [
        {"id": "1", "media_type": "anime", "status": "planned", "total": 10, "progress": 0, "tier": None},
        {"id": "2", "media_type": "manga", "status": "planned", "total": 20, "progress": 0, "tier": None},
        {"id": "3", "media_type": "anime", "status": "completed", "total": 5, "progress": 5, "tier": "A"},
    ]
    data = build_dashboard(rows, now=NOW)
    assert data["burnbacklog"] == 2
    assert data["burndown"]["units"] == 30
    assert data["burndown"]["daysAtDefault"] == 2
    assert data["burndown"]["projection"][-1]["remaining"] == 0

    no_totals = [
        {"id": "1", "media_type": "anime", "status": "planned", "total": 0},
        {"id": "2", "media_type": "manga", "status": "planned", "total": 0},
    ]
    data2 = build_dashboard(no_totals, now=NOW)
    assert data2["burndown"]["units"] == 2
    assert "1 unit each" in data2["burndown"]["basis"]


def test_reference_metrics_watch_hours_require_duration():
    rows = [
        anime(total=12, progress=12, duration=24),
        anime(id="anime:2", title="No Duration", total=10, progress=5, duration=0),
    ]
    data = build_dashboard(rows, now=NOW)
    assert data["watchHours"]["tracked"] == 1
    assert data["watchHours"]["hours"] == 4.8

    data2 = build_dashboard([anime(total=10, progress=5, duration=0)], now=NOW)
    assert data2["watchHours"]["hours"] is None


def test_reference_metrics_crud_refresh_and_parity():
    rows = [anime(), book()]
    first = json.dumps(build_dashboard(rows, now=NOW), sort_keys=True, default=str)
    second = json.dumps(build_dashboard(rows, now=NOW), sort_keys=True, default=str)
    assert first == second
    unfiltered = json.dumps(build_dashboard(rows, filters={"media": "all"}, now=NOW),
                            sort_keys=True, default=str)
    assert unfiltered == first

    added = rows + [anime(id="anime:3", title="Added", status="completed", total=5, progress=5)]
    data_added = build_dashboard(added, now=NOW)
    assert data_added["kpis"]["total"] == 3
    assert data_added["kpis"]["completed"] == 3
    data_removed = build_dashboard(added[:-1], now=NOW)
    assert data_removed["kpis"]["total"] == 2
    assert data_removed["kpis"]["completed"] == 2


def test_reference_metrics_status_matrix_and_decades():
    rows = [
        anime(year=2020, status="completed"),
        book(year=2021, status="watching"),
        book(id="manga:2", title="Manga Two", media_type="manga", year=2021, status="dropped",
             progress=0, total=10),
    ]
    data = build_dashboard(rows, now=NOW)
    assert data["statusByMedia"]["anime"]["done"] == 1
    assert data["statusByMedia"]["manga"]["active"] == 1
    assert data["statusByMedia"]["manga"]["dropped"] == 1
    assert data["decadeBreakdown"][0]["decade"] == "2020s"
    assert data["decadeBreakdown"][0]["total"] == 3