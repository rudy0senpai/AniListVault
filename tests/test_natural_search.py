"""Local premise-search relevance and ordering tests."""

from __future__ import annotations

from animevault.services.providers.base import AnimeMetadata
from animevault.services import search as search_module
from animevault.services.search import (
    SearchService,
    descriptive_match_score,
    is_descriptive_query,
)


class _Provider:
    name = "test"

    def __init__(self, results):
        self.results = results
        self.queries = []

    def is_available(self):
        return True

    def search(self, query, limit=10):
        self.queries.append(query)
        return self.results[:limit]


def _without_embeddings(monkeypatch):
    monkeypatch.setattr(search_module, "_local_embedding_model", lambda: None)


def test_detects_premise_queries_but_not_regular_titles():
    assert is_descriptive_query("anime about a detective trapped in a time loop")
    assert is_descriptive_query("looking for an anime with a cooking competition")
    assert not is_descriptive_query("Pokemon")
    assert not is_descriptive_query("Fullmetal Alchemist")
    assert not is_descriptive_query("The Irregular at Magic High School Visitor Arc")


def test_descriptive_score_prefers_matching_local_synopsis(monkeypatch):
    _without_embeddings(monkeypatch)
    query = "anime about a detective trapped in a time loop"
    relevant = AnimeMetadata(
        title="Clockwork Mystery",
        synopsis="A detective is trapped in a repeating time loop while investigating a murder.",
    )
    unrelated = AnimeMetadata(
        title="Goal Rush",
        synopsis="A high school soccer team trains for a national championship.",
    )
    assert descriptive_match_score(query, relevant) > descriptive_match_score(query, unrelated)


def test_search_ranks_descriptive_queries_by_synopsis_locally(monkeypatch):
    _without_embeddings(monkeypatch)
    local_cache = {}
    monkeypatch.setattr(
        search_module.cache,
        "get",
        lambda key, **kwargs: local_cache.get(key),
    )
    monkeypatch.setattr(
        search_module.cache,
        "put",
        lambda key, value: local_cache.__setitem__(key, value),
    )
    provider = _Provider([
        AnimeMetadata(
            title="Goal Rush",
            synopsis="A high school soccer team trains for a national championship.",
            anilist_id=2,
        ),
        AnimeMetadata(
            title="Clockwork Mystery",
            synopsis="A detective is trapped in a repeating time loop while investigating a murder.",
            anilist_id=1,
        ),
    ])
    service = SearchService(providers=[provider])

    # A conventional title search seeds local descriptions from provider data.
    service.search("clockwork")
    query_count = len(provider.queries)
    results = service.search("anime about a detective trapped in a time loop")

    assert [item.best_title() for item in results] == ["Clockwork Mystery", "Goal Rush"]
    assert len(provider.queries) == query_count  # premise query stays local


def test_descriptive_search_with_empty_local_index_does_not_call_provider(monkeypatch):
    monkeypatch.setattr(search_module.cache, "get", lambda *args, **kwargs: None)
    provider = _Provider([AnimeMetadata(title="Should Not Be Retrieved", anilist_id=9)])
    results = SearchService(providers=[provider]).search(
        "anime about a detective trapped in a time loop"
    )
    assert results == []
    assert provider.queries == []


def test_empty_synopsis_scores_zero_and_embedding_failure_falls_back(monkeypatch):
    monkeypatch.setattr(search_module, "_local_embedding_model", lambda: None)
    query = "anime about a detective trapped in a time loop"
    assert descriptive_match_score(query, AnimeMetadata(title="No description")) == 0

    class BrokenModel:
        def encode(self, *args, **kwargs):
            raise RuntimeError("local model unavailable")

    monkeypatch.setattr(search_module, "_local_embedding_model", lambda: BrokenModel())
    score = descriptive_match_score(
        query,
        AnimeMetadata(synopsis="A detective is trapped in a repeating time loop."),
    )
    assert score > 0
