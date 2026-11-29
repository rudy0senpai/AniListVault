"""Qt-free recommendation service wrapping the recovered anime_recommender model."""

from __future__ import annotations

import logging
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from animevault.services.feedback_store import FeedbackStore, default_state_dir
from animevault.services.library_adapter import library_to_rows, owned_provider_ids, row_from_anime
from animevault.services.poster import download_poster, get_poster_path_for_url
from animevault.services.recommendations import anime_recommender as rec

logger = logging.getLogger(__name__)

_MODE_ALIASES = {
    "balanced": "balanced",
    "safe": "safe",
    "discover": "discover",
}

_CARD_FIELDS = (
    "id",
    "malId",
    "title",
    "titleJp",
    "img",
    "score",
    "type",
    "episodes",
    "year",
    "tags",
    "studios",
    "synopsis",
    "url",
    "match",
    "reasons",
    "airing",
    "status",
)


def normalize_mode(mode: str | None) -> str:
    """Map UI mode names explicitly to anime_recommender.MODES keys."""
    key = str(mode or "balanced").strip().lower()
    mapped = _MODE_ALIASES.get(key)
    if mapped is None or mapped not in rec.MODES:
        raise ValueError(f"Unsupported recommendation mode: {mode!r}")
    return mapped


def _row_to_model_entry(row: dict[str, Any]) -> dict[str, Any]:
    """Adapt a normalized library_adapter row into anime_recommender's internal entry shape.

    Note: anime_recommender uses ``malId`` internally for AniList GraphQL queries
    and candidate ID exclusion. We pass ``row['anilist_id']`` there while keeping
    ``anilist_id`` and ``mal_id`` separate in ``library_adapter`` and owned-ID checks.
    """
    tier_rating = rec.TIER.get(str(row.get("tier") or "").strip().upper())
    user_rating = tier_rating if tier_rating is not None else row.get("score")
    return {
        "title": row.get("title") or "",
        "mal_id": row.get("anilist_id"),
        "status": row.get("status") or "",
        "userRating": user_rating,
        "genres": row.get("genres") or [],
        "studios": row.get("studios") or [],
        "type": row.get("format") or "",
        "year": row.get("year"),
        "episodes": row.get("episodes") or None,
        "finishedAt": row.get("completed_date") or "",
    }


def _best_poster_urls(candidate: dict[str, Any]) -> tuple[str, str]:
    """Return (primary_img, fallback_img) using cached local file if present, else remote URLs."""
    urls = [
        str(candidate.get("img") or "").strip(),
        str(candidate.get("imgFallback") or "").strip(),
        str(candidate.get("malImg") or "").strip(),
    ]
    valid_urls = [u for u in urls if u]
    for u in valid_urls:
        if u.startswith("file:///"):
            return u, ""
        if u.startswith("http"):
            cached = get_poster_path_for_url(u)
            if cached.exists() and cached.stat().st_size > 512:
                return cached.resolve().as_uri(), u
    primary = valid_urls[0] if valid_urls else ""
    fallback = valid_urls[1] if len(valid_urls) > 1 else ""
    return primary, fallback


def _normalize_card(candidate: dict[str, Any]) -> dict[str, Any]:
    """Normalize a ranked candidate dict to the React frontend card schema."""
    img, img_fallback = _best_poster_urls(candidate)
    return {
        "id": candidate.get("id"),
        "malId": candidate.get("malId"),
        "title": candidate.get("title") or "",
        "titleJp": candidate.get("titleJp") or "",
        "img": img,
        "imgFallback": img_fallback,
        "score": candidate.get("score"),
        "type": candidate.get("type") or "",
        "episodes": candidate.get("episodes"),
        "year": candidate.get("year"),
        "tags": list(candidate.get("tags") or []),
        "studios": list(candidate.get("studios") or []),
        "synopsis": candidate.get("synopsis") or "",
        "url": candidate.get("url") or "",
        "match": candidate.get("match"),
        "reasons": list(candidate.get("reasons") or []),
        "airing": bool(candidate.get("airing")),
        "status": candidate.get("status") or "",
    }


class RecService:
    """Authoritative recommendation service coordinating adapter, model, cache, and feedback."""

    def __init__(
        self,
        state_dir: str | Path | None,
        library_provider: Callable[[], list[Any]],
        row_fn: Callable[[Any], dict[str, Any] | None] = row_from_anime,
        client_factory: Callable[[rec.Cache], Any] | None = None,
    ) -> None:
        resolved_dir = Path(state_dir) if state_dir is not None else default_state_dir()
        self.state_dir = str(resolved_dir)
        self.library = library_provider
        self.row_fn = row_fn
        self.store = FeedbackStore(resolved_dir)
        self._client_factory = client_factory or (lambda cache: rec.AniListClient(cache=cache))

    def _build_rows_and_owned(self) -> tuple[list[dict[str, Any]], dict[str, set[int]], set[str]]:
        records = list(self.library() or [])
        if self.row_fn is row_from_anime:
            rows = library_to_rows(records)
        else:
            rows = [r for r in (self.row_fn(rec_item) for rec_item in records) if r]
        owned = owned_provider_ids(records)
        owned_titles: set[str] = set()
        for row in rows:
            t = rec.norm_title(row.get("title"))
            if t:
                owned_titles.add(t)
            t_ja = rec.norm_title(row.get("title_ja"))
            if t_ja:
                owned_titles.add(t_ja)
        return rows, owned, owned_titles

    def run(
        self,
        mode: str = "balanced",
        limit: int = 60,
        force: bool = False,
        progress: Callable[[str], None] | None = None,
    ) -> dict[str, Any]:
        mode_key = normalize_mode(mode)
        rows, owned, owned_titles = self._build_rows_and_owned()
        model_rows = [_row_to_model_entry(r) for r in rows]

        st = self.store.load_state()
        fb = st["feedback"]
        profile = rec.build_profile(model_rows, fb)
        sig = rec.fetch_signature(profile)
        fetched = False

        if force or not st.get("pool") or st.get("sig") != sig:
            shuffle = int(st.get("shuffle", 0)) + (1 if force else 0)
            cache = rec.Cache(os.path.join(self.state_dir, "cache.json"))
            client = self._client_factory(cache)
            try:
                pool, meta = rec.gather_candidates(profile, client, shuffle=shuffle, on_progress=progress)
                cache.flush()
                self.store.update_pool(pool=pool, sig=sig, meta=meta, shuffle=shuffle)
                fetched = True
            except Exception as exc:
                if st.get("pool"):
                    logger.warning("Online recommendation fetch failed (%s); falling back to cached pool.", exc)
                    if progress:
                        progress("AniList unavailable — ranking cached recommendations…")
                else:
                    raise

        st = self.store.load_state()
        fb = st["feedback"]
        profile = rec.build_profile(model_rows, fb)
        pool = st.get("pool", [])

        # Exclude any candidate already in the user's library (by AniList ID, MAL ID, or title).
        filtered_pool = [
            c
            for c in pool
            if c.get("id") not in owned["anilist"]
            and (c.get("malId") is None or c.get("malId") not in owned["mal"])
            and rec.norm_title(c.get("title")) not in owned_titles
            and (not c.get("titleJp") or rec.norm_title(c.get("titleJp")) not in owned_titles)
        ]

        ranked = rec.rank_candidates(filtered_pool, profile, mode_key, limit, fb) if filtered_pool else []

        return {
            "mode": mode_key,
            "fetched": fetched,
            "updatedAt": datetime.now().isoformat(timespec="seconds"),
            "profile": {
                "size": profile.size,
                "rated": profile.rated,
                "mean": profile.mean,
                "topTags": [t["name"] for t in profile.top_tags],
                "avoidTags": [t["name"] for t in profile.avoid_tags],
            },
            "items": [_normalize_card(c) for c in ranked],
        }

    def feedback(self, action: str, cid: int | str) -> None:
        self.store.record_feedback(action, cid)

    def candidate(self, cid: int | str) -> dict[str, Any] | None:
        return self.store.get_candidate(cid)

    def reset_feedback(self) -> None:
        self.store.reset_feedback()

    def resolve_poster(self, cid: int | str) -> str:
        """Fetch and cache a poster locally for *cid* (AniList extraLarge -> large -> MAL -> local fallback)."""
        cand = self.candidate(cid) or {}
        urls = [
            str(cand.get("img") or "").strip(),
            str(cand.get("imgFallback") or "").strip(),
            str(cand.get("malImg") or "").strip(),
        ]

        # If cached candidate had no AniList cover URL, query AniList (cached) by ID.
        if not any(u.startswith("http") for u in urls):
            try:
                cache = rec.Cache(os.path.join(self.state_dir, "cache.json"))
                client = self._client_factory(cache)
                fresh = client.anime(int(cid))
                cache.flush()
                if fresh:
                    for key in ("img", "imgFallback"):
                        val = str(fresh.get(key) or "").strip()
                        if val and val not in urls:
                            urls.insert(0, val)
            except Exception as exc:
                logger.debug("AniList poster lookup failed for %s: %s", cid, exc)

        # Try downloading in priority order via AnimeVault's poster cache.
        for url in urls:
            if not url.startswith("http"):
                continue
            local_path = download_poster(url, timeout=10)
            if local_path:
                return Path(local_path).resolve().as_uri()

        # Last-resort MAL image fallback if malId is available.
        mal_id = cand.get("malId")
        if mal_id:
            try:
                import json as _json
                import urllib.request
                req = urllib.request.Request(
                    f"https://api.jikan.moe/v4/anime/{int(mal_id)}",
                    headers={"User-Agent": "AnimeVault/1.0"},
                )
                with urllib.request.urlopen(req, timeout=8) as resp:
                    payload = _json.load(resp)
                images = ((payload.get("data") or {}).get("images") or {})
                mal_url = (
                    (images.get("jpg") or {}).get("large_image_url")
                    or (images.get("jpg") or {}).get("image_url")
                    or (images.get("webp") or {}).get("large_image_url")
                    or ""
                )
                if mal_url:
                    local_path = download_poster(mal_url, timeout=10)
                    if local_path:
                        return Path(local_path).resolve().as_uri()
                    return mal_url
            except Exception as exc:
                logger.debug("MAL/Jikan poster fallback failed for malId=%s: %s", mal_id, exc)

        return ""
