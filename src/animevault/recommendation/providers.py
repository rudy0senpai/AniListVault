from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .models import RecommendationCandidate


def _category(exc: Exception) -> str:
    if isinstance(exc, TimeoutError):
        return "timeout"
    if isinstance(exc, ConnectionError):
        return "network"
    if isinstance(exc, (ValueError, KeyError)):
        return "invalid"
    return "error"


@dataclass
class ProviderBatch:
    candidates: list[RecommendationCandidate] = field(default_factory=list)
    stats: dict[str, dict[str, Any]] = field(default_factory=dict)
    errors: list[dict[str, Any]] = field(default_factory=list)


class JikanCandidateProvider:
    name = "JikanCandidateProvider"

    def __init__(self, service):
        self.service = service

    def discover(self, profile, **kwargs):
        seeds = [
            (seed.mal_id, seed.title)
            for seed in profile.positive_seeds
            if seed.mal_id is not None and seed.media_type in ("anime", "TV", "tv")
        ]
        genres = sorted({str(genre).lower() for genre in profile.positive_genres})

        try:
            related = list(
                self.service.recommendations_for(seeds, genres=genres, **kwargs) or []
            )
        except Exception as exc:
            return ProviderBatch(
                errors=[
                    {
                        "source": self.name,
                        "category": _category(exc),
                        "error": str(exc),
                    }
                ]
            )

        try:
            genre_candidates = list(
                self.service.genre_candidates(genres, **kwargs) or []
            )
        except Exception as exc:
            return ProviderBatch(
                candidates=related,
                stats={self.name: {"related": len(related)}},
                errors=[
                    {
                        "source": self.name,
                        "category": _category(exc),
                        "error": str(exc),
                    }
                ],
            )

        return ProviderBatch(
            candidates=related + genre_candidates,
            stats={self.name: {"related": len(related)}},
        )


class ProviderManager:
    def __init__(self, providers):
        self.providers = list(providers)

    def discover(self, profile, **kwargs):
        candidates: list[RecommendationCandidate] = []
        stats: dict[str, dict[str, Any]] = {}
        errors: list[dict[str, Any]] = []

        for provider in self.providers:
            try:
                if callable(getattr(provider, "discover", None)):
                    batch = provider.discover(profile, **kwargs)
                else:  # pragma: no cover - defensive
                    batch = provider.discover(profile)
                candidates.extend(batch.candidates)
                for key, value in (batch.stats or {}).items():
                    stats.setdefault(key, {}).update(value)
                errors.extend(batch.errors or [])
            except Exception as exc:
                errors.append(
                    {
                        "source": type(provider).__name__,
                        "category": _category(exc),
                        "error": str(exc),
                    }
                )

        return ProviderBatch(candidates=candidates, stats=stats, errors=errors)
