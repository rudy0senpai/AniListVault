from __future__ import annotations

from typing import Any

from .models import RecommendationCandidate, RecommendationResult
from .profile import build_profile, media_type_of


def _category(exc: Exception) -> str:
    if isinstance(exc, TimeoutError):
        return "timeout"
    if isinstance(exc, ConnectionError):
        return "network"
    if isinstance(exc, (ValueError, KeyError)):
        return "invalid"
    return "error"


class HybridRecommendationEngine:
    def __init__(
        self,
        library,
        provider=None,
        cache=None,
        feedback_store=None,
        feature_cache_dir=None,
        online_discovery: bool = True,
    ):
        self.library = list(library)
        self.provider = provider
        self.cache = cache
        self.feedback_store = feedback_store
        self.feature_cache_dir = feature_cache_dir
        self.online_discovery = online_discovery
        self.profile = build_profile(self.library)
        self.stats: dict[str, Any] = {"owned_excluded": 0}
        self.status = "ok"
        self.errors: list[dict[str, Any]] = []

    def _owned(self, candidate: RecommendationCandidate) -> bool:
        candidate_media = media_type_of(candidate)
        for item in self.library:
            item_media = media_type_of(item)
            if candidate_media and item_media and candidate_media != item_media:
                continue
            if candidate.mal_id is not None and getattr(item, "mal_id", None) == candidate.mal_id:
                return True

            titles = {candidate.title}
            if candidate.title_en:
                titles.add(candidate.title_en)
            item_titles = {getattr(item, "title", "") or ""}
            for attribute in ("title_en", "title_ja"):
                value = getattr(item, attribute, None)
                if value:
                    item_titles.add(value)
            if titles & item_titles:
                return True
        return False

    def _result(
        self,
        candidate: RecommendationCandidate,
        is_cached: bool = False,
        breakdown: dict[str, float] | None = None,
    ) -> RecommendationResult:
        return RecommendationResult(
            title=candidate.title,
            media_type=candidate.media_type,
            genres=candidate.genres,
            score_breakdown=breakdown or {"genre_theme": 0.0},
            is_cached=is_cached,
            score=candidate.score,
        )

    def _dedupe(self, candidates: list[RecommendationCandidate]):
        seen: set[tuple] = set()
        unique: list[RecommendationCandidate] = []
        for candidate in candidates:
            key = (
                candidate.mal_id,
                candidate.media_type,
                candidate.title.lower(),
                candidate.title_en.lower() if candidate.title_en else "",
            )
            if key in seen:
                continue
            seen.add(key)
            unique.append(candidate)
        return unique

    def get_recommendations(self, n: int = 5):
        self.stats = {"owned_excluded": 0}
        self.errors = []
        self.profile = build_profile(self.library)

        if not self.online_discovery:
            if self.cache is not None:
                cached, _stale = self.cache.read(allow_stale=True)
                if cached:
                    results = [
                        self._result(item, is_cached=True) for item in cached
                    ]
                    self.status = "offline_cached"
                    return results[:n]
            self.status = "offline_cached"
            return []

        related: list[RecommendationCandidate] = []
        genre_candidates: list[RecommendationCandidate] = []
        related_error: dict[str, Any] | None = None

        if self.provider is not None:
            if hasattr(self.provider, "discover") and not (
                hasattr(self.provider, "recommendations_for")
                and hasattr(self.provider, "genre_candidates")
            ):
                try:
                    batch = self.provider.discover(self.profile)
                    related = list(getattr(batch, "candidates", []) or [])
                    for key, value in (getattr(batch, "stats", {}) or {}).items():
                        self.stats.setdefault(key, {}).update(value)
                    self.errors.extend(getattr(batch, "errors", []) or [])
                except Exception as exc:
                    related_error = {
                        "source": "provider_manager",
                        "category": _category(exc),
                        "error": str(exc),
                    }
                    self.errors.append(related_error)
            else:
                try:
                    if hasattr(self.provider, "reset_diagnostics"):
                        self.provider.reset_diagnostics()
                    related = list(self.provider.recommendations_for(self.profile) or [])
                except Exception as exc:
                    related_error = {
                        "source": "related_recommendations",
                        "category": _category(exc),
                        "error": str(exc),
                    }
                    self.errors.append(related_error)
                try:
                    genre_candidates = list(
                        self.provider.genre_candidates(self.profile) or []
                    )
                except Exception as exc:
                    self.errors.append(
                        {
                            "source": "genre_candidates",
                            "category": _category(exc),
                            "error": str(exc),
                        }
                    )

        candidates = list(related) + list(genre_candidates)
        owned = [candidate for candidate in candidates if self._owned(candidate)]
        self.stats["owned_excluded"] = len(owned)
        candidates = [
            candidate for candidate in candidates if not self._owned(candidate)
        ]
        candidates = self._dedupe(candidates)

        positive_genres = {
            str(genre).lower() for genre in self.profile.positive_genres
        }
        scored = []
        for candidate in candidates:
            genre_theme = len(
                {str(genre).lower() for genre in candidate.genres}
                & positive_genres
            )
            scored.append(
                (
                    float(genre_theme) + float(candidate.score or 0) * 0.01,
                    candidate,
                    {"genre_theme": float(genre_theme)},
                )
            )
        scored.sort(key=lambda item: (-item[0], item[1].title.lower()))
        results = [
            self._result(item, breakdown=breakdown)
            for _score, item, breakdown in scored
        ]

        self.status = "partial_provider_failure" if related_error is not None else "ok"
        return results[:n]

    def get_preference_summary(self) -> dict[str, Any]:
        return {
            "discovery_stats": {
                "owned_excluded": self.stats.get("owned_excluded", 0),
            },
            "profile": {
                "positive_genres": dict(self.profile.positive_genres),
                "negative_genres": dict(self.profile.negative_genres),
            },
        }
