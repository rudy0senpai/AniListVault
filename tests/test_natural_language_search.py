from __future__ import annotations

from datetime import datetime, timezone
from unittest.mock import Mock

from animevault.media_types import MEDIA_ANIME, MEDIA_MANHWA, MEDIA_MANHUA, MEDIA_MANGA
from animevault.models.anime import Anime
from animevault.models.literature import Literature
from animevault.services.natural_language_search import (
    execute_natural_query,
    format_condition,
    parse_natural_query,
    update_condition_value,
)
from animevault.ui.main_window import MainWindow
from animevault.ui.settings_service import LocalizationService


FIXED_NOW = datetime(2026, 5, 15, 12, 0, tzinfo=timezone.utc)


def _anime(
    title: str,
    *,
    status: str = "plan_to_watch",
    score: float | None = None,
    genres: list[str] | None = None,
    episodes: int = 0,
    episodes_watched: int = 0,
    duration: int = 0,
    status_changed_at: str | None = None,
    synopsis: str = "",
    media_type: str = "",
) -> Anime:
    return Anime(
        id=None,
        title=title,
        status=status,
        score=score,
        genres=genres or [],
        episodes=episodes,
        episodes_watched=episodes_watched,
        duration=duration,
        status_changed_at=status_changed_at,
        synopsis=synopsis,
        media_type=media_type,
    )


def test_query_parses_completed_genre_and_rating_conditions(isolated_database):
    plan = parse_natural_query(
        "Show completed fantasy anime rated above 8",
        default_category=MEDIA_ANIME,
        now=FIXED_NOW,
    )
    matching = _anime(
        "Fantasy Finale",
        status="completed",
        score=9,
        genres=["Fantasy"],
    )
    low_score = _anime(
        "Low Rated",
        status="completed",
        score=8,
        genres=["Fantasy"],
    )
    wrong_genre = _anime(
        "Comedy Finale",
        status="completed",
        score=9,
        genres=["Comedy"],
    )

    results = execute_natural_query(
        [matching, low_score, wrong_genre],
        plan,
        now=FIXED_NOW,
    )

    assert not plan.errors
    assert results.items == [matching]


def test_reading_phrases_map_to_literature_statuses(isolated_database):
    reading = parse_natural_query(
        "Currently reading manga",
        default_category=MEDIA_ANIME,
        now=FIXED_NOW,
    )
    to_read = parse_natural_query(
        "Manga to read",
        default_category=MEDIA_ANIME,
        now=FIXED_NOW,
    )
    reading_any_literature = parse_natural_query(
        "Currently reading",
        default_category=MEDIA_ANIME,
        now=FIXED_NOW,
    )

    assert reading.categories == (MEDIA_MANGA,)
    assert any(condition.field == "status" and condition.value == "watching" for condition in reading.conditions)
    assert any(condition.field == "status" and condition.value == "plan_to_watch" for condition in to_read.conditions)
    assert set(reading_any_literature.categories) == {MEDIA_MANGA, MEDIA_MANHWA, MEDIA_MANHUA}


def test_dropped_this_year_uses_status_change_date(isolated_database):
    plan = parse_natural_query(
        "Show everything I dropped this year",
        now=FIXED_NOW,
    )
    current = _anime(
        "Dropped this year",
        status="dropped",
        status_changed_at="2026-02-01T10:00:00+00:00",
    )
    previous = _anime(
        "Dropped last year",
        status="dropped",
        status_changed_at="2025-12-31T10:00:00+00:00",
    )
    not_dropped = _anime(
        "Completed this year",
        status="completed",
        status_changed_at="2026-03-01T10:00:00+00:00",
    )

    results = execute_natural_query(
        [current, previous, not_dropped],
        plan,
        now=FIXED_NOW,
    )

    assert results.items == [current]


def test_abandoned_more_than_six_months_ago_uses_status_date(isolated_database):
    plan = parse_natural_query(
        "Anime I abandoned more than six months ago",
        now=FIXED_NOW,
    )
    old = _anime(
        "Old drop",
        status="dropped",
        status_changed_at="2025-10-01T10:00:00+00:00",
    )
    recent = _anime(
        "Recent drop",
        status="dropped",
        status_changed_at="2026-01-01T10:00:00+00:00",
    )

    results = execute_natural_query([old, recent], plan, now=FIXED_NOW)

    assert results.items == [old]


def test_similarity_ranks_local_metadata_and_applies_extra_filters(isolated_database):
    reference = _anime(
        "Reference",
        status="completed",
        genres=["fantasy"],
        synopsis="A young hero discovers a hidden magical world.",
        media_type="TV",
    )
    matching = _anime(
        "Matching",
        status="completed",
        genres=["fantasy"],
        synopsis="A young hero discovers a hidden magical world.",
        media_type="TV",
    )
    wrong_status = _anime(
        "Wrong status",
        status="watching",
        genres=["fantasy"],
        synopsis="A young hero discovers a hidden magical world.",
        media_type="TV",
    )
    plan = parse_natural_query(
        "Anime similar to Reference with completed status",
        now=FIXED_NOW,
    )

    results = execute_natural_query(
        [reference, matching, wrong_status],
        plan,
        now=FIXED_NOW,
    )

    assert results.items == [matching]
    assert results.explanations["anime:" + str(id(matching))].score == 1


def test_genre_overlap_alone_does_not_rank_a_similarity_candidate(isolated_database):
    reference = _anime("Reference", genres=["fantasy"], media_type="TV")
    candidate = _anime("Candidate", genres=["fantasy"], media_type="TV")
    plan = parse_natural_query("anime similar to Reference", now=FIXED_NOW)

    results = execute_natural_query([reference, candidate], plan, now=FIXED_NOW)

    assert results.items == []
    assert any("Insufficient shared metadata" in warning for warning in results.warnings)


def test_weekend_results_exclude_finished_dropped_and_unknown_totals(isolated_database):
    plan = parse_natural_query(
        "What can I finish this weekend?",
        now=FIXED_NOW,
        weekend_hours=1,
    )
    nearly_finished = _anime(
        "Nearly finished",
        status="watching",
        episodes=12,
        episodes_watched=10,
    )
    finished = _anime(
        "Finished",
        status="watching",
        episodes=12,
        episodes_watched=12,
    )
    completed = _anime("Completed", status="completed", episodes=12)
    dropped = _anime("Dropped", status="dropped", episodes=12)
    unknown_total = _anime("Unknown total", status="watching")

    results = execute_natural_query(
        [nearly_finished, finished, completed, dropped, unknown_total],
        plan,
        now=FIXED_NOW,
    )

    assert results.items == [nearly_finished]
    assert results.explanations["anime:" + str(id(nearly_finished))].remaining_minutes == 48
    assert "Missing runtime is estimated at 24 minutes per episode." in results.warnings
    assert "Titles with unknown episode totals were excluded from duration estimates." in results.warnings


def test_weekend_status_condition_rejects_conflicting_explicit_status(isolated_database):
    plan = parse_natural_query(
        "Show completed anime this weekend",
        now=FIXED_NOW,
    )

    assert "The query requests mutually exclusive statuses." in plan.errors


def test_weekend_query_uses_anime_when_current_library_category_is_literature(isolated_database):
    plan = parse_natural_query(
        "What can I finish this weekend?",
        default_category=MEDIA_MANGA,
        now=FIXED_NOW,
    )
    literature_only = parse_natural_query(
        "What manga can I finish this weekend?",
        now=FIXED_NOW,
    )

    assert plan.categories == (MEDIA_ANIME,)
    assert "Weekend runtime estimates are available only for Anime." in literature_only.errors


def test_status_one_of_condition_can_be_refined(isolated_database):
    plan = parse_natural_query("anime this weekend", now=FIXED_NOW)
    status_index = next(
        index for index, condition in enumerate(plan.conditions)
        if condition.field == "status"
    )

    update_condition_value(plan, status_index, "watching, completed")

    assert plan.conditions[status_index].value == ("watching", "completed")


def test_weekend_status_condition_formats_each_status_for_interpretation(isolated_database):
    plan = parse_natural_query("anime this weekend", now=FIXED_NOW)
    condition = next(
        condition for condition in plan.conditions
        if condition.field == "status"
    )

    formatted = format_condition(condition, plan, LocalizationService.get_catalog("ja"))

    assert "∈" in formatted
    assert "watching" not in formatted
    assert "plan_to_watch" not in formatted


def test_removing_similarity_condition_returns_to_filter_intent(isolated_database):
    plan = parse_natural_query("anime similar to Reference", now=FIXED_NOW)
    host = type(
        "SearchHost",
        (),
        {
            "_natural_search_plan": plan,
            "refresh": Mock(),
        },
    )()
    similarity_index = next(
        index for index, condition in enumerate(plan.conditions)
        if condition.field == "similarity"
    )

    MainWindow._remove_natural_condition(host, similarity_index)

    assert plan.intent == "filter"
    assert plan.reference_title is None
    host.refresh.assert_called_once_with()


def test_status_change_timestamp_is_preserved_and_updated_on_status_change(
    isolated_database,
    db_conn,
):
    item = _anime("Timestamped", status_changed_at="2025-01-01T00:00:00+00:00")
    item.save()
    initial_timestamp = item.status_changed_at

    item.score = 8
    item.save()
    unchanged = Anime.find_by_id(item.id)
    assert unchanged is not None
    assert unchanged.status_changed_at == initial_timestamp

    item.status = "completed"
    item.save()
    changed = Anime.find_by_id(item.id)
    assert changed is not None
    assert changed.status_changed_at != initial_timestamp

    db_conn.execute(
        "UPDATE anime SET status_changed_at = NULL WHERE id = ?",
        (item.id,),
    )
    db_conn.commit()
    legacy = Anime.find_by_id(item.id)
    assert legacy is not None
    legacy.score = 9
    legacy.save()
    assert Anime.find_by_id(item.id).status_changed_at is None


def test_literature_status_timestamps_and_categories_use_existing_models(
    isolated_database,
    db_conn,
):
    entries = [
        Literature(id=None, title=category, category=category, status="watching")
        for category in (MEDIA_MANGA, MEDIA_MANHWA, MEDIA_MANHUA)
    ]
    for item in entries:
        item.save()

    saved = Literature.all()

    assert {item.category for item in saved} == {MEDIA_MANGA, MEDIA_MANHWA, MEDIA_MANHUA}
    assert all(item.status_changed_at for item in saved)

    manga = Literature.find_by_id(entries[0].id)
    assert manga is not None
    initial_timestamp = manga.status_changed_at
    manga.notes = "Unrelated edit"
    manga.save()
    assert Literature.find_by_id(manga.id).status_changed_at == initial_timestamp

    manga.status = "completed"
    manga.save()
    assert Literature.find_by_id(manga.id).status_changed_at != initial_timestamp

    db_conn.execute(
        "UPDATE literature SET status_changed_at = NULL WHERE id = ?",
        (manga.id,),
    )
    db_conn.commit()
    legacy = Literature.find_by_id(manga.id)
    assert legacy is not None
    legacy.notes = "Preserve unknown history"
    legacy.save()
    assert Literature.find_by_id(manga.id).status_changed_at is None


def test_all_supported_locales_include_natural_search_ui_strings():
    for locale in LocalizationService.SUPPORTED_LANGUAGES:
        catalog = LocalizationService.get_catalog(locale)
        assert catalog["Natural Language Search"]
        assert catalog["Results: {count} titles"].count("{count}") == 1
        assert catalog["English query understanding is supported; other input languages are not parsed."]


def test_natural_search_uses_descriptive_words_to_filter_and_rank_library_items(isolated_database):
    dragon = _anime(
        "Dragon Maid",
        synopsis="A dragon leaves her world and becomes a maid for a human.",
        genres=["Fantasy"],
    )
    unrelated = _anime(
        "School Days",
        synopsis="A student romance at an ordinary high school.",
        genres=["Romance"],
    )
    plan = parse_natural_query("An anime with dragon", now=FIXED_NOW)

    results = execute_natural_query([unrelated, dragon], plan, now=FIXED_NOW)

    assert not plan.errors
    assert results.items == [dragon]
    assert any(condition.field == "text" for condition in plan.conditions)


def test_natural_search_normalizes_inflected_descriptive_terms(isolated_database):
    detective = _anime(
        "Time Loop Case Files",
        synopsis="A detective relives the same day while investigating a murder.",
    )
    unrelated = _anime(
        "Dragon Maid",
        synopsis="A dragon becomes a maid for a human.",
    )
    plan = parse_natural_query("Anime about a time-looping detective", now=FIXED_NOW)

    results = execute_natural_query([unrelated, detective], plan, now=FIXED_NOW)

    assert results.items == [detective]

