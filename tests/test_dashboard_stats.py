from datetime import datetime

import pytest

from animevault.ui.dashboard_stats import (
    build_dashboard,
    filter_dashboard_records,
    norm_media,
    norm_status,
    normalize_dashboard_filters,
)


def test_unknown_status_and_media_are_not_relabelled_as_valid_values():
    assert norm_status("corrupt-state") == "unknown"
    assert norm_media("corrupt-media") == "unknown"
    data = build_dashboard([{"id": 1, "media_type": "corrupt-media", "status": "corrupt-state"}], now=datetime(2026, 1, 1))
    assert data["kpis"]["total"] == 1
    assert sum(row["count"] for row in data["media"]) == 1
    assert sum(row["count"] for row in data["status"]) == 1


def test_null_scores_and_totals_remain_unavailable_and_filter_options_are_real():
    data = build_dashboard([{"id": 7, "title": "Actual", "media_type": "anime", "status": "completed", "score": None,
                            "progress": None, "total": None, "genres": ["Action", "Action"]}], now=datetime(2026, 1, 1))
    assert data["kpis"]["avgScore"] is None
    assert data["kpis"]["ratedCount"] == 0
    assert data["kpis"]["episodes"] == [0, 0]
    assert data["genres"] == [{"label": "Action", "count": 1, "media": "anime"}]
    assert data["options"]["genre"] == [{"value": "Action", "label": "Action"}]


def test_activity_date_window_does_not_hide_undated_or_stale_library_records():
    data = build_dashboard(
        [
            {"id": 1, "title": "Stale", "media_type": "anime", "status": "completed",
             "completed_date": "2024-01-01"},
            {"id": 2, "title": "Recent", "media_type": "manga", "status": "reading",
             "last_date": "2026-11-02"},
            {"id": 3, "title": "Undated", "media_type": "manga", "status": "reading"},
        ],
        filters={"dates": "365d"},
        now=datetime(2026, 11, 23),
    )

    assert data["kpis"]["total"] == 3
    assert {row["key"]: row["count"] for row in data["media"]} == {"anime": 1, "manga": 2}
    assert data["months"] == [{"ym": "2026-11", "count": 1}]
    assert data["personalActivity"]["recordedItems"] == 1
    assert data["personalActivity"]["recordedEvents"] == 1
    assert data["personalActivity"]["completedTitles"] == 0
    assert data["activity"] == [
        {"date": "2026-11-02", "label": "Last progress", "title": "Recent", "media": "manga",
         "type": "last_progress", "id": 2}
    ]


def test_activity_date_window_filters_events_individually_without_losing_release_analytics():
    data = build_dashboard(
        [
            {
                "id": 4,
                "title": "Mixed dates",
                "media_type": "anime",
                "status": "completed",
                "first_date": "2024-01-03",
                "last_date": "2026-11-20",
                "completed_date": "2026-11-21",
                "year": 2020,
            }
        ],
        filters={"dates": "30d"},
        now=datetime(2026, 11, 23),
    )

    assert data["kpis"]["total"] == 1
    assert data["years"] == [{"year": 2020, "count": 1}]
    assert data["months"] == [{"ym": "2026-11", "count": 2}]
    assert [row["label"] for row in data["activity"]] == ["Completed", "Last progress"]
    assert data["personalActivity"]["starts"] == 0
    assert data["personalActivity"]["completionDates"] == 1
    assert data["personalActivity"]["completedTitles"] == 1


def test_dashboard_has_separate_personal_and_library_metrics_for_all_media():
    records = [
        {
            "id": "anime:1", "title": "Show", "media_type": "anime", "status": "watching",
            "year": 2017, "first_date": "2017-03-01", "last_date": "2017-03-02",
            "progress": 6, "total": 12, "score": 8.5, "favorite": True,
            "genres": ["Action", "Action"], "poster_present": True,
            "description_present": True, "release_date": True,
        },
        {
            "id": "manga:2", "title": "Comic", "media_type": "manga", "status": "completed",
            "year": 2018, "completed_date": "2017-03-02", "progress": 40, "total": 40,
            "genres": ["Action"], "poster_present": False, "description_present": False,
            "release_date": False,
        },
        {
            "id": "manhwa:3", "title": "Webtoon", "media_type": "manhwa", "status": "reading",
            "year": 2018, "first_date": "2019-01-05", "progress": 10, "total": None,
            "genres": ["Drama"], "poster_present": True, "description_present": True,
            "release_date": True,
        },
        {
            "id": "manhua:4", "title": "Chinese comic", "media_type": "manhua",
            "status": "plan_to_read", "year": None, "genres": [],
        },
    ]

    data = build_dashboard(records, now=datetime(2026, 11, 23))

    assert data["kpis"]["categoryTotals"] == {
        "anime": 1, "manga": 1, "manhwa": 1, "manhua": 1,
    }
    assert data["kpis"]["episodes"] == [6, 12]
    assert data["kpis"]["chapters"] == [50, 40]
    assert data["kpis"]["progressPercent"] == 75.0
    assert data["kpis"]["finishedItems"] == 1
    assert data["personalActivity"]["starts"] == 2
    assert data["personalActivity"]["completionDates"] == 1
    assert data["personalActivity"]["currentlyWatching"] == 1
    assert data["personalActivity"]["currentlyReading"] == 1
    assert data["activityByMedia"] == [
        {"key": "anime", "label": "Anime", "count": 2},
        {"key": "manga", "label": "Manga", "count": 1},
        {"key": "manhwa", "label": "Manhwa", "count": 1},
        {"key": "manhua", "label": "Manhua", "count": 0},
    ]
    assert data["months"] == [
        {"ym": "2017-03", "count": 3},
        {"ym": "2017-04", "count": 0},
        {"ym": "2017-05", "count": 0},
        {"ym": "2017-06", "count": 0},
        {"ym": "2017-07", "count": 0},
        {"ym": "2017-08", "count": 0},
        {"ym": "2017-09", "count": 0},
        {"ym": "2017-10", "count": 0},
        {"ym": "2017-11", "count": 0},
        {"ym": "2017-12", "count": 0},
        {"ym": "2018-01", "count": 0},
        {"ym": "2018-02", "count": 0},
        {"ym": "2018-03", "count": 0},
        {"ym": "2018-04", "count": 0},
        {"ym": "2018-05", "count": 0},
        {"ym": "2018-06", "count": 0},
        {"ym": "2018-07", "count": 0},
        {"ym": "2018-08", "count": 0},
        {"ym": "2018-09", "count": 0},
        {"ym": "2018-10", "count": 0},
        {"ym": "2018-11", "count": 0},
        {"ym": "2018-12", "count": 0},
        {"ym": "2019-01", "count": 1},
    ]
    assert len(data["heat"]["2017"]) == 12
    assert data["heat"]["2017"]["3"] == 3
    assert data["heat"]["2017"]["4"] == 0
    assert data["metadataCompleteness"]["poster"]["missing"] == 2
    assert data["metadataCompleteness"]["description"]["missing"] == 2
    assert data["metadataCompleteness"]["genres"]["missing"] == 1
    assert data["metadataCompleteness"]["releaseDate"]["missing"] == 2
    assert data["metadataCompleteness"]["progressTotal"]["missing"] == 2
    assert data["ratingDistribution"] == [{"score": "8.5", "count": 1}]


def test_year_and_activity_type_filters_have_explicit_scopes():
    records = [
        {"id": 1, "title": "A", "media_type": "anime", "status": "completed", "year": 2020,
         "first_date": "2017-03-01", "completed_date": "2017-03-02"},
        {"id": 2, "title": "B", "media_type": "manga", "status": "reading", "year": 2017,
         "last_date": "2017-03-03"},
    ]

    data = build_dashboard(
        records,
        filters={"year": "2020", "activity_type": "completed"},
        now=datetime(2026, 11, 23),
    )

    assert data["kpis"]["total"] == 1
    assert data["months"] == [{"ym": "2017-03", "count": 1}]
    assert data["activity"][0]["type"] == "completed"


def test_activity_window_includes_exactly_the_requested_number_of_calendar_days():
    data = build_dashboard(
        [
            {"id": 1, "media_type": "anime", "last_date": "2026-10-24"},
            {"id": 2, "media_type": "anime", "last_date": "2026-10-25"},
            {"id": 3, "media_type": "anime", "last_date": "2026-11-23"},
        ],
        filters={"dates": "30d"},
        now=datetime(2026, 11, 23),
    )

    assert data["kpis"]["total"] == 3
    assert data["personalActivity"]["recordedEvents"] == 2
    assert data["months"] == [{"ym": "2026-10", "count": 1}, {"ym": "2026-11", "count": 1}]


def test_radial_breakdowns_use_real_records_and_match_library_filters():
    records = [
        {
            "id": "anime:1", "title": "Alpha", "media_type": "anime", "status": "completed",
            "year": 2020, "score": 9, "favorite": True, "progress": 12, "total": 12,
            "genres": ["Action", "Drama"], "studios": ["Studio A"], "first_date": "2020-01-01",
        },
        {
            "id": "anime:2", "title": "Beta", "media_type": "anime", "status": "watching",
            "year": 2021, "score": None, "favorite": False, "progress": 3, "total": 12,
            "genres": ["Action"], "studios": ["Studio B"],
        },
        {
            "id": "manga:3", "title": "Gamma", "media_type": "manga", "status": "completed",
            "year": 2022, "progress": 8, "total": 8, "genres": ["Drama"],
            "authors": ["Writer"], "artists": ["Artist"], "last_date": "2022-03-01",
        },
        {
            "id": "manhwa:4", "title": "Delta", "media_type": "manhwa", "status": "reading",
            "year": None, "progress": 0, "total": None, "genres": [],
        },
    ]

    data = build_dashboard(records, filters={"ranking": "highest_score"}, now=datetime(2026, 1, 1))
    radial = data["radial"]
    dimensions = {dimension["key"]: dimension for dimension in radial["dimensions"]}
    genres = {segment["label"]: segment for segment in dimensions["genre"]["segments"]}

    assert radial["count"] == 4
    assert radial["allCount"] == 4
    assert genres["Action"]["count"] == 2
    assert genres["Drama"]["count"] == 2
    assert genres["Unknown"]["count"] == 1
    assert genres["Action"]["percent"] == 50
    assert dimensions["studio"]["overlap"] is True
    assert dimensions["author"]["overlap"] is True
    assert radial["titles"][0]["id"] == "anime:1"
    assert {row["id"] for row in filter_dashboard_records(
        records, {"genre": ["Action", "Drama"]}
    )} == {"anime:1", "anime:2", "manga:3"}
    assert [row["id"] for row in filter_dashboard_records(
        records, {"studio": "Studio A"}
    )] == ["anime:1"]
    assert {row["id"] for row in filter_dashboard_records(
        records, {"studio": "__not_applicable__"}
    )} == {"manga:3", "manhwa:4"}
    assert [row["id"] for row in filter_dashboard_records(
        records, {"activity_event": "started"}
    )] == ["anime:1"]


def test_radial_dimensions_and_rankings_follow_available_data():
    records = [
        {"id": 1, "title": "Low", "media_type": "anime", "status": "watching",
         "score": 4, "progress": 1, "total": 10},
        {"id": 2, "title": "High", "media_type": "anime", "status": "completed",
         "score": 9, "progress": 10, "total": 10},
    ]

    data = build_dashboard(records, filters={"ranking": "highest_score"})
    radial = data["radial"]

    assert [item["value"] for item in radial["rankings"]] == [
        "title_asc", "title_desc", "highest_score", "lowest_score",
        "most_progress", "least_progress",
    ]
    assert [item["title"] for item in radial["titles"]] == ["High", "Low"]
    assert "studio" not in {dimension["key"] for dimension in radial["dimensions"]}
    assert "activity" not in {dimension["key"] for dimension in radial["dimensions"]}


def test_dashboard_query_filters_validate_multi_values_and_ignore_unrelated_keys():
    assert normalize_dashboard_filters({
        "genre": [" Action ", "Drama", "Action"],
        "unknown": "ignored",
    }) == {"genre": ["Action", "Drama"]}

    with pytest.raises(ValueError, match="Invalid values"):
        normalize_dashboard_filters({"genre": ["Action", 4]})
