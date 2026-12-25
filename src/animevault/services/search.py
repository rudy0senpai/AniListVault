"""Multi-provider anime search and metadata coordination service."""

from __future__ import annotations

import difflib
import logging
import re
from pathlib import Path
from typing import Optional

from animevault.models.anime import Anime
from animevault.services import cache
from animevault.services.providers.anilist import AniListProvider
from animevault.services.providers.base import AnimeMetadata, BaseProvider, ProviderError
from animevault.services.diagnostics import sanitize_error
from animevault.services.providers.jikan import JikanProvider
from animevault.services.providers.kitsu import KitsuProvider
from animevault.services.providers.tmdb import TmdbProvider

logger = logging.getLogger(__name__)

_WORDS = re.compile(r"[\w']+", re.UNICODE)
_EMBEDDING_MODEL = None
_EMBEDDING_MODEL_CHECKED = False


def _local_embedding_model():
    """Load the optional MiniLM model only when it already exists locally.

    No model is downloaded and no query is sent to a new service.
    """
    global _EMBEDDING_MODEL, _EMBEDDING_MODEL_CHECKED
    if _EMBEDDING_MODEL_CHECKED:
        return _EMBEDDING_MODEL
    _EMBEDDING_MODEL_CHECKED = True
    try:
        from sentence_transformers import SentenceTransformer
        import os

        configured = os.environ.get("ANIMEVAULT_LOCAL_EMBEDDING_MODEL")
        candidate_paths = [Path(configured)] if configured else []
        hf_cache = (
            Path.home() / ".cache" / "huggingface" / "hub" /
            "models--sentence-transformers--all-MiniLM-L6-v2"
        )
        candidate_paths.extend(sorted((hf_cache / "snapshots").glob("*")) if (hf_cache / "snapshots").exists() else [])
        candidate_paths.append(hf_cache)
        local_path = next((path for path in candidate_paths if path and path.exists()), None)
        if local_path is not None:
            _EMBEDDING_MODEL = SentenceTransformer(
                str(local_path), local_files_only=True
            )
    except Exception as exc:
        logger.debug("Optional local search embeddings unavailable: %s", exc)
    return _EMBEDDING_MODEL


def is_descriptive_query(query: str) -> bool:
    """Recognize premise-like queries without changing ordinary title search."""
    text = query.casefold()
    words = _WORDS.findall(text)
    intent_phrases = (
        "anime about ", "anime where ", "anime with ", "looking for an anime",
        "story of ", "plot of ", "similar to ", "like an anime",
    )
    premise_verbs = (
        "trapped", "stuck", "caught", "reincarnat", "becomes", "must ",
        "trying to ", "survive", "follows a ", "journey of ", "where a ",
    )
    return any(phrase in text for phrase in intent_phrases) or (
        len(words) >= 5 and any(verb in text for verb in premise_verbs)
    )


def descriptive_match_score(query: str, candidate: AnimeMetadata) -> float:
    """Score a premise query against a candidate's synopsis locally (0–100)."""
    synopsis = " ".join((candidate.synopsis or "").split())
    if not synopsis:
        return 0.0

    model = _local_embedding_model()
    if model is not None:
        try:
            vectors = model.encode([query, synopsis], normalize_embeddings=True)
            return max(0.0, min(100.0, float(vectors[0] @ vectors[1]) * 100.0))
        except Exception as exc:
            logger.debug("Local embedding ranking failed; using lexical fallback: %s", exc)

    query_terms = {word for word in _WORDS.findall(query.casefold()) if len(word) > 2}
    synopsis_terms = {word for word in _WORDS.findall(synopsis.casefold()) if len(word) > 2}
    overlap = len(query_terms & synopsis_terms) / max(1, len(query_terms))
    try:
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.metrics.pairwise import cosine_similarity

        vectors = TfidfVectorizer(ngram_range=(1, 2), stop_words="english").fit_transform(
            [query, synopsis]
        )
        tfidf = float(cosine_similarity(vectors[0:1], vectors[1:2])[0][0])
    except Exception:
        # Pure-Python cosine similarity fallback avoids requiring scikit-learn at runtime.
        from collections import Counter
        import math

        q_counts = Counter(w for w in _WORDS.findall(query.casefold()) if len(w) > 2)
        s_counts = Counter(w for w in _WORDS.findall(synopsis.casefold()) if len(w) > 2)
        dot = sum(q_counts[w] * s_counts.get(w, 0) for w in q_counts)
        q_norm = math.sqrt(sum(c * c for c in q_counts.values()))
        s_norm = math.sqrt(sum(c * c for c in s_counts.values()))
        tfidf = dot / (q_norm * s_norm) if (q_norm and s_norm) else overlap
    return max(0.0, min(100.0, (0.65 * overlap + 0.35 * tfidf) * 100.0))


def calculate_match_score(query: str, candidate: AnimeMetadata) -> float:
    """Calculate match relevance score (higher is better).

    Considers exact match, word prefix, and string similarity.
    Includes all available title representations: English, Japanese, Korean,
    Chinese, Manhwa, Manhua, and alternative titles.
    """
    q = query.strip().lower()
    titles = [
        candidate.title,
        candidate.title_en,
        candidate.title_romaji,
        candidate.title_ja,
        candidate.title_ko,
        candidate.title_zh,
        candidate.title_manhwa,
        candidate.title_manhua,
    ] + candidate.synonyms
    titles = [t.strip().lower() for t in titles if t and t.strip()]

    if not titles:
        return 0.0

    score = 0.0
    for t in titles:
        if t == q:
            score = max(score, 100.0)
        elif t.startswith(q + " ") or t.startswith(q + ":"):
            # e.g. "Naruto: Shippuden" for query "Naruto"
            score = max(score, 70.0)
        elif q in t:
            score = max(score, 50.0)
        else:
            sim = difflib.SequenceMatcher(None, q, t).ratio() * 45.0
            score = max(score, sim)

    # Boost TV series or movies over obscure formats if ambiguous
    if candidate.media_type in ("TV", "MOVIE"):
        score += 2.0

    return score


class SearchService:
    """Coordinates search across available providers with caching and fallback."""

    def __init__(self, providers: Optional[list[BaseProvider]] = None) -> None:
        if providers is not None:
            self._providers = providers
        else:
            # AniList primary, followed by Kitsu, Jikan and optional TMDB.
            self._providers = [
                AniListProvider(),
                KitsuProvider(),
                JikanProvider(),
                TmdbProvider(),
            ]
        self.last_cache_hit = False

    @property
    def providers(self) -> list[BaseProvider]:
        return self._providers

    def search(
        self, query: str, limit: int = 15, *, force_refresh: bool = False
    ) -> list[AnimeMetadata]:
        """Search across providers with title matching or local premise matching."""
        q = query.strip()
        self.last_cache_hit = False
        if not q:
            return []

        # Premise queries are deliberately local-only: they search descriptions
        # accumulated in the local cache and never go to provider APIs.
        if is_descriptive_query(q):
            return self.search_local_descriptive(q, limit=limit)

        cache_key = f"search:multi:{q.casefold()}:{int(limit)}"
        cached = None if force_refresh else cache.get(cache_key, ttl=cache.TTL_METADATA)
        if cached is not None and isinstance(cached, list):
            self.last_cache_hit = True
            logger.debug("Cache hit for search %r", q)
            # Reconstruct AnimeMetadata objects from cached dicts
            items = [AnimeMetadata(**item) for item in cached]
            self._record_local_search_results(items)
            return items

        all_results: list[AnimeMetadata] = []
        seen_keys: set[str] = set()
        last_provider_error: ProviderError | None = None

        for provider in self._providers:
            if not provider.is_available():
                logger.debug("Skipping unavailable provider %s", provider.name)
                continue

            try:
                logger.info("Searching %s for %r", provider.name, q)
                results = provider.search(q, limit=limit)
                for r in results:
                    # Deduplicate within search results
                    dedup_key = (
                        f"mal:{r.mal_id}" if r.mal_id
                        else f"anilist:{r.anilist_id}" if r.anilist_id
                        else f"title:{r.best_title().lower()}:{r.season_year}"
                    )
                    if dedup_key not in seen_keys:
                        seen_keys.add(dedup_key)
                        all_results.append(r)

                # If primary provider returned strong matches, we don't need to hammer remaining
                if all_results and any(calculate_match_score(q, r) >= 90.0 for r in all_results):
                    break
            except ProviderError as exc:
                exc.provider = exc.provider or provider.name
                logger.warning("Provider %s error searching %r: %s", provider.name, q, sanitize_error(exc))
                if exc.status_code != 404:
                    last_provider_error = exc
                continue
            except Exception as exc:
                logger.warning("Unexpected error from %s: %s", provider.name, sanitize_error(exc))
                continue

        # Do not mislabel provider/auth/network failures as a title not-found.
        if not all_results and last_provider_error is not None:
            raise last_provider_error

        # Ordinary title queries retain the existing provider-title ordering.
        all_results.sort(key=lambda r: calculate_match_score(q, r), reverse=True)
        final_results = all_results[:limit]

        if final_results:
            try:
                cache.put(cache_key, [vars(r) for r in final_results])
            except Exception:
                pass
            self._record_local_search_results(final_results)

        return final_results

    def _record_local_search_results(self, results: list[AnimeMetadata]) -> None:
        """Accumulate provider descriptions locally for future premise searches."""
        key = "search:catalog:anime"
        existing = cache.get(key, ttl=cache.TTL_METADATA) or []
        by_identity: dict[str, dict] = {}
        for item in existing:
            if isinstance(item, dict):
                identity = self._metadata_identity(item)
                if identity:
                    by_identity[identity] = item
        for result in results:
            data = vars(result).copy()
            identity = self._metadata_identity(data)
            if identity:
                by_identity[identity] = data
        # Bound the local synopsis index to avoid unbounded cache growth.
        cache.put(key, list(by_identity.values())[-2500:])

    @staticmethod
    def _metadata_identity(data: dict) -> str:
        for provider_id in ("anilist_id", "mal_id", "kitsu_id", "tmdb_id"):
            value = data.get(provider_id)
            if value:
                return f"{provider_id}:{value}"
        title = str(data.get("title") or data.get("title_en") or data.get("title_romaji") or "")
        return f"title:{title.casefold().strip()}" if title.strip() else ""

    def search_local_descriptive(
        self, query: str, limit: int = 15
    ) -> list[AnimeMetadata]:
        """Find premise matches in cached provider descriptions, without I/O."""
        try:
            payload = cache.get("search:catalog:anime", ttl=cache.TTL_METADATA) or []
            candidates = [AnimeMetadata(**item) for item in payload if isinstance(item, dict)]
        except Exception as exc:
            logger.debug("Could not read local anime description index: %s", exc)
            return []
        candidates = [item for item in candidates if item.synopsis]
        candidates.sort(
            key=lambda item: (
                0.30 * calculate_match_score(query, item)
                + 0.70 * descriptive_match_score(query, item)
            ),
            reverse=True,
        )
        return candidates[:max(0, int(limit))]

    def find_duplicate_in_library(self, meta: AnimeMetadata) -> Optional[Anime]:
        """Check if an anime corresponding to *meta* is already in the library."""
        # 1. By provider IDs
        match = Anime.find_by_provider_id(
            anilist_id=meta.anilist_id,
            mal_id=meta.mal_id,
            kitsu_id=meta.kitsu_id,
            tmdb_id=meta.tmdb_id,
        )
        if match:
            return match

        # 2. By title - include all available title representations
        # (English, Japanese, Korean, Chinese, Manhwa, Manhua, etc.)
        title_fields = [
            meta.title,
            meta.title_en,
            meta.title_romaji,
            meta.title_ja,
            meta.title_ko,
            meta.title_zh,
            meta.title_manhwa,
            meta.title_manhua,
        ]
        for t in title_fields:
            if t and t.strip():
                match = Anime.find_by_title(t)
                if match:
                    return match

        return None
