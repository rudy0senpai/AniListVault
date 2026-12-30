"""Group library entries into cards using AniList sequel/prequel links.

The module deliberately keeps database access out of the grouping logic so it
can be unit-tested with synthetic records and a small relations cache.

Card model
----------
* TV / TV_SHORT / ONA records that belong to the same AniList relation
  component become one combined card.  The card lists every season and shows
  the total number of episodes across those seasons.
* Movies, OVAs, specials and other non-series media always remain individual
  cards.  They may be used as a bridge between seasons in the relation graph,
  but they are not members of the combined card.
* Records without an AniList ID, records whose AniList ID is not present in
  the cache, and records that failed to resolve remain visible as individual
  cards.
"""

from __future__ import annotations

import json
import logging
import os
import time
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any, Optional

import requests

logger = logging.getLogger(__name__)

URL = "https://graphql.anilist.co"
SERIES = {"TV", "TV_SHORT", "ONA"}

# AniList's ``format`` enum plus the aliases some sources use in ``media_type``.
_FORMAT_VALUES = {
    "TV",
    "TV_SHORT",
    "ONA",
    "MOVIE",
    "OVA",
    "SPECIAL",
    "PPV",
    "OTHER",
    "MANGA",
    "NOVEL",
    "ONE_SHOT",
    "MUSIC",
    "UNKNOWN",
}

# Origin/source labels that are not series formats; report them as ANIME.
_ORIGIN_LABELS = {"ANIME", "MYANIMELIST", "MALANIMELIST"}

QUERY = """
query ($ids: [Int]) {
  Page(perPage: 50) {
    media(id_in: $ids, type: ANIME) {
      id
      format
      episodes
      title { english romaji native }
      startDate { year month day }
      relations { edges { relationType node { id type } } }
    }
  }
}
"""

MAL_QUERY = """
query ($ids: [Int]) {
  Page(perPage: 50) {
    media(idMal: $ids, type: ANIME) {
      id
      idMal
    }
  }
}
"""

_BATCH_SIZE = 50
_DEFAULT_TIMEOUT = 20
_DEFAULT_MAX_RETRIES = 3
_DEFAULT_RATE_LIMIT_RETRIES = 3


class FranchiseRateLimitError(RuntimeError):
    """Raised when AniList keeps returning HTTP 429."""


# ── Small object/record helpers ───────────────────────────────────────────


def _get(obj: Any, name: str, default: Any = None) -> Any:
    if isinstance(obj, Mapping):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _as_int(value: Any) -> Optional[int]:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value if value > 0 else None
    if isinstance(value, float) and value.is_integer() and value > 0:
        return int(value)
    if isinstance(value, str):
        text = value.strip()
        if text.isdigit():
            return int(text)
    return None


def _record_id(record: Any) -> Optional[int]:
    return _as_int(_get(record, "id"))


def _record_anilist_id(record: Any) -> Optional[int]:
    return _as_int(_get(record, "anilist_id", _get(record, "anilistId")))


def _record_mal_id(record: Any) -> Optional[int]:
    return _as_int(_get(record, "mal_id", _get(record, "malId")))


def _record_title(record: Any) -> str:
    value = _get(record, "title")
    if isinstance(value, Mapping):
        return str(
            value.get("english")
            or value.get("romaji")
            or value.get("native")
            or ""
        )
    return str(value or "")


def _record_episodes(record: Any) -> int:
    value = _get(record, "episodes")
    if value is None:
        value = _get(record, "chapters")
    try:
        return max(0, int(value or 0))
    except (TypeError, ValueError):
        return 0


def _normalise_format(value: Any) -> str:
    return str(value or "").strip().upper()


def _record_format(record: Any) -> str:
    """Return the best format-like value for a record.

    ``format`` wins when present.  ``media_type`` is usually an origin/format
    such as ``"ANIME"`` rather than a series format, so a real ``type`` (or a
    format-like ``media_type``) takes precedence over it.  The old fallback is
    kept for sources that only supply a non-format label.
    """
    value = _get(record, "format")
    if value:
        return _normalise_format(value)
    for key in ("media_type", "type"):
        text = _normalise_format(_get(record, key))
        if text in _FORMAT_VALUES:
            return text
    for key in ("media_type", "type"):
        text = _normalise_format(_get(record, key))
        if text in _ORIGIN_LABELS:
            return "ANIME"
    for key in ("media_type", "type"):
        value = _get(record, key)
        if value:
            return _normalise_format(value)
    return ""


def _record_season(record: Any) -> str:
    return str(_get(record, "season", "") or "")


def _record_season_year(record: Any) -> Optional[int]:
    value = _get(record, "season_year")
    try:
        return int(value) if value not in (None, "") else None
    except (TypeError, ValueError):
        return None


def _record_dates(record: Any) -> tuple[str, str]:
    started = _get(record, "aired_from", _get(record, "started_at", ""))
    ended = _get(record, "aired_to", _get(record, "ended_at", ""))
    return str(started or ""), str(ended or "")


def _media_title(media: Mapping[str, Any]) -> str:
    return _record_title(media)


def _media_episodes(media: Mapping[str, Any]) -> int:
    try:
        return max(0, int(media.get("episodes") or 0))
    except (TypeError, ValueError):
        return 0


def _media_format(media: Mapping[str, Any]) -> str:
    value = media.get("format")
    if value:
        return _normalise_format(value)
    for key in ("media_type", "type"):
        value = media.get(key)
        text = _normalise_format(value)
        if text in _FORMAT_VALUES:
            return text
    for key in ("media_type", "type"):
        value = media.get(key)
        if value:
            return _normalise_format(value)
    return ""


def _media_id(media: Mapping[str, Any]) -> Optional[int]:
    return _as_int(media.get("id"))


def _media_dates(media: Mapping[str, Any]) -> tuple[str, str]:
    start = media.get("startDate") or {}
    end = media.get("endDate") or {}
    if not isinstance(start, Mapping):
        start = {}
    if not isinstance(end, Mapping):
        end = {}
    year = start.get("year")
    month = start.get("month")
    day = start.get("day")
    if year or month or day:
        return f"{year or 0}-{month or 0:02d}-{day or 0:02d}", ""
    return "", ""


def _air_tuple(record_or_media: Any) -> tuple[int, int, int]:
    """Return a sortable date tuple; missing dates sort last."""
    if isinstance(record_or_media, Mapping) and "startDate" in record_or_media:
        start = record_or_media.get("startDate") or {}
        if isinstance(start, Mapping):
            return (
                int(start.get("year") or 0),
                int(start.get("month") or 0),
                int(start.get("day") or 0),
            )
    started = _get(record_or_media, "aired_from", _get(record_or_media, "started_at", ""))
    text = str(started or "")
    if len(text) >= 4 and text[:4].isdigit():
        year = int(text[:4])
        month = int(text[5:7]) if len(text) >= 7 and text[5:7].isdigit() else 0
        day = int(text[8:10]) if len(text) >= 10 and text[8:10].isdigit() else 0
        return year, month, day
    return 9999, 99, 99


def _summary(
    record: Any,
    media: Optional[Mapping[str, Any]] = None,
) -> dict[str, Any]:
    """Build a JSON-safe member description from a library record and/or media."""
    if media is None and not isinstance(record, Mapping):
        # A model is fine; a plain dict with no media is also fine.
        pass

    record_id = _record_id(record)
    anilist_id = _record_anilist_id(record)
    mal_id = _record_mal_id(record)
    if media is not None:
        if anilist_id is None:
            anilist_id = _media_id(media)
        if record_id is None:
            record_id = anilist_id
        if mal_id is None:
            mal_id = _as_int(media.get("idMal"))

    title = _record_title(record) or _media_title(media or {}) or "Untitled"
    episodes = _record_episodes(record) or _media_episodes(media or {})
    fmt = _record_format(record) or _media_format(media or {})
    season = _record_season(record)
    if not season and isinstance(media, Mapping):
        # AniList's season field is not part of the current query; the row's
        # own metadata is authoritative when present.
        season = ""
    season_year = _record_season_year(record)
    aired_from, aired_to = _record_dates(record)
    if not aired_from and isinstance(media, Mapping):
        aired_from, _ = _media_dates(media)
    if not aired_to and isinstance(media, Mapping):
        _, aired_to = _media_dates(media)

    return {
        "record_id": record_id,
        "anilist_id": anilist_id,
        "mal_id": mal_id,
        "title": title,
        "episodes": episodes,
        "format": fmt,
        "season": season,
        "season_year": season_year,
        "aired_from": aired_from,
        "aired_to": aired_to,
        "air_date": f"{aired_from or ''} → {aired_to or ''}".strip(" →"),
    }


def _normalise_cache(cache: Mapping[int, Any] | Mapping[str, Any]) -> dict[int, Any]:
    """Accept both int keys (in memory) and JSON string keys."""
    if cache is None:
        return {}
    result: dict[int, Any] = {}
    for key, value in cache.items():
        parsed = _as_int(key)
        if parsed is None or not isinstance(value, Mapping):
            continue
        result[parsed] = value
    return result


def load_cache(path: Optional[str | Path] = None) -> dict[int, Any]:
    """Load the persisted relations cache, converting JSON keys back to int."""
    cache_path = Path(path) if path is not None else franchise_cache_path()
    try:
        raw = json.loads(cache_path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except (OSError, json.JSONDecodeError) as exc:
        logger.warning("Could not read franchise cache %s: %s", cache_path, exc)
        return {}

    if isinstance(raw, Mapping) and isinstance(raw.get("relations"), Mapping):
        raw = raw["relations"]
    if not isinstance(raw, Mapping):
        return {}

    result: dict[int, Any] = {}
    for key, value in raw.items():
        parsed = _as_int(key)
        if parsed is None or not isinstance(value, Mapping):
            continue
        result[parsed] = value
    return result


def save_cache(
    cache: Mapping[int, Any],
    path: Optional[str | Path] = None,
) -> Path:
    """Atomically save the relations cache with string JSON keys."""
    cache_path = Path(path) if path is not None else franchise_cache_path()
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {str(key): value for key, value in _normalise_cache(cache).items()}
    temporary = cache_path.with_name(
        f".{cache_path.name}.{os.getpid()}.{time.time_ns()}.tmp"
    )
    try:
        temporary.write_text(
            json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
            encoding="utf-8",
        )
        os.replace(temporary, cache_path)
    finally:
        if temporary.exists():
            try:
                temporary.unlink()
            except OSError:
                pass
    return cache_path


def franchise_cache_path() -> Path:
    """Return the default on-disk cache location.

    ``ANIMEVAULT_FRANCHISE_CACHE`` can point at a specific file (useful for
    tests and portable installs).  Otherwise the existing AnimeVault cache
    directory is used.
    """
    override = os.environ.get("ANIMEVAULT_FRANCHISE_CACHE", "").strip()
    if override:
        return Path(override).expanduser()
    try:
        from animevault.services import cache as cache_service

        return cache_service.cache_dir() / "franchise_relations.json"
    except Exception:
        return Path.home() / ".animevault" / "franchise_relations.json"


# ── GraphQL transport ─────────────────────────────────────────────────────


def _post_graphql(
    query: str,
    variables: dict[str, Any],
    *,
    session: Optional[requests.Session] = None,
    max_retries: int = _DEFAULT_MAX_RETRIES,
    rate_limit_retries: int = _DEFAULT_RATE_LIMIT_RETRIES,
    timeout: float | int = _DEFAULT_TIMEOUT,
) -> dict[str, Any]:
    """POST a GraphQL query with bounded retries.

    HTTP 429 is retried according to ``Retry-After`` (or exponential
    backoff).  Other retryable statuses get a short backoff.  If retries are
    exhausted, :class:`FranchiseRateLimitError` or the underlying request
    error is raised so the caller can show the library ungrouped.
    """
    post = session.post if session is not None else requests.post
    last_error: Exception | str = "AniList request failed"

    for attempt in range(max(1, int(max_retries))):
        try:
            response = post(
                URL,
                json={"query": query, "variables": variables},
                timeout=timeout,
            )
        except requests.RequestException as exc:
            last_error = exc
            if attempt + 1 >= max(1, int(max_retries)):
                raise
            time.sleep(min(8.0, 0.5 * (2 ** attempt)))
            continue

        if response.status_code == 429:
            if attempt + 1 >= max(1, int(rate_limit_retries)):
                retry_after = _retry_after(response)
                raise FranchiseRateLimitError(
                    "AniList rate limit exceeded"
                    + (f" (retry after {retry_after:g}s)" if retry_after else "")
                )
            delay = _retry_after(response)
            if delay is None:
                delay = min(60.0, 2.0 ** attempt)
            logger.warning("AniList rate limited; waiting %.1fs", delay)
            time.sleep(delay)
            continue

        if response.status_code >= 500:
            last_error = f"AniList HTTP {response.status_code}"
            if attempt + 1 >= max(1, int(max_retries)):
                raise RuntimeError(last_error)
            time.sleep(min(8.0, 0.5 * (2 ** attempt)))
            continue

        response.raise_for_status()
        payload = response.json()
        if isinstance(payload, dict) and payload.get("errors"):
            messages = payload["errors"]
            if isinstance(messages, list):
                text = "; ".join(str(item.get("message", item)) for item in messages)
            else:
                text = str(messages)
            raise RuntimeError(f"AniList GraphQL error: {text}")
        if not isinstance(payload, dict) or "data" not in payload:
            raise RuntimeError("AniList response did not contain a data object")
        return payload["data"]

    raise RuntimeError(str(last_error))


def _retry_after(response: Any) -> Optional[float]:
    raw = response.headers.get("Retry-After") if hasattr(response, "headers") else None
    if raw is None:
        return None
    try:
        return max(0.0, float(raw))
    except (TypeError, ValueError):
        return None


def linked_ids(media: Mapping[str, Any]) -> list[int]:
    """Return AniList IDs linked by PREQUEL/SEQUEL relations."""
    if not isinstance(media, Mapping):
        return []
    relations = media.get("relations") or {}
    edges = relations.get("edges") if isinstance(relations, Mapping) else None
    if not isinstance(edges, list):
        return []
    result: list[int] = []
    for edge in edges:
        if not isinstance(edge, Mapping):
            continue
        relation_type = str(edge.get("relationType") or "").upper()
        if relation_type not in {"PREQUEL", "SEQUEL"}:
            continue
        node = edge.get("node")
        if not isinstance(node, Mapping):
            continue
        if str(node.get("type") or "").upper() != "ANIME":
            continue
        media_id = _as_int(node.get("id"))
        if media_id is not None:
            result.append(media_id)
    return result


# ── Fetching ─────────────────────────────────────────────────────────────


def fetch_chain(
    ids: Iterable[int],
    cache: dict[int, Any],
    *,
    session: Optional[requests.Session] = None,
    max_retries: int = _DEFAULT_MAX_RETRIES,
    rate_limit_retries: int = _DEFAULT_RATE_LIMIT_RETRIES,
    timeout: float | int = _DEFAULT_TIMEOUT,
) -> dict[int, Any]:
    """Fetch *ids* and every PREQUEL/SEQUEL neighbour into *cache*.

    This performs network I/O and therefore belongs in a background worker.
    Missing entries are added to *cache*; already-cached entries are not
    refetched.  If the network fails part-way, whatever was fetched remains in
    the cache and the exception propagates.
    """
    if cache is None:
        raise TypeError("cache must be a mutable mapping")

    todo = {_as_int(value) for value in ids if _as_int(value) is not None}
    todo.difference_update(cache.keys())
    queued: set[int] = set()

    while todo:
        batch = [value for value in todo if value not in queued][:_BATCH_SIZE]
        if not batch:
            break
        queued.update(batch)
        todo.difference_update(batch)

        data = _post_graphql(
            QUERY,
            {"ids": batch},
            session=session,
            max_retries=max_retries,
            rate_limit_retries=rate_limit_retries,
            timeout=timeout,
        )
        page = data.get("Page") if isinstance(data, Mapping) else None
        media_list = page.get("media") if isinstance(page, Mapping) else None
        if not isinstance(media_list, list):
            raise RuntimeError("AniList response did not contain a media list")

        for media in media_list:
            if not isinstance(media, Mapping):
                continue
            media_id = _media_id(media)
            if media_id is None:
                continue
            cache[media_id] = media
            for linked_id in linked_ids(media):
                if linked_id not in cache and linked_id not in queued:
                    todo.add(linked_id)

    return cache


def resolve_mal_to_anilist(
    records: Iterable[Any],
    *,
    session: Optional[requests.Session] = None,
    max_retries: int = _DEFAULT_MAX_RETRIES,
    rate_limit_retries: int = _DEFAULT_RATE_LIMIT_RETRIES,
    timeout: float | int = _DEFAULT_TIMEOUT,
) -> dict[int, int]:
    """Map MAL IDs to AniList IDs for records that only have a MAL ID."""
    pending: list[tuple[int, Any]] = []
    for record in records:
        if _record_anilist_id(record) is not None:
            continue
        mal_id = _record_mal_id(record)
        if mal_id is not None:
            pending.append((mal_id, record))

    mapping: dict[int, int] = {}
    todo = {mal_id for mal_id, _ in pending}
    queued: set[int] = set()
    while todo:
        batch = [value for value in todo if value not in queued][:_BATCH_SIZE]
        if not batch:
            break
        queued.update(batch)
        todo.difference_update(batch)
        data = _post_graphql(
            MAL_QUERY,
            {"ids": batch},
            session=session,
            max_retries=max_retries,
            rate_limit_retries=rate_limit_retries,
            timeout=timeout,
        )
        page = data.get("Page") if isinstance(data, Mapping) else None
        media_list = page.get("media") if isinstance(page, Mapping) else None
        if not isinstance(media_list, list):
            raise RuntimeError("AniList response did not contain a media list")
        for media in media_list:
            if not isinstance(media, Mapping):
                continue
            anilist_id = _media_id(media)
            if anilist_id is None:
                continue
            response_mal = _as_int(media.get("idMal"))
            if response_mal is not None:
                mapping[response_mal] = anilist_id
        # Fallback for providers that omit idMal: preserve request order.
        if all("idMal" not in media for media in media_list if isinstance(media, Mapping)):
            for mal_id, media in zip(batch, media_list):
                if isinstance(media, Mapping) and _media_id(media) is not None:
                    mapping[mal_id] = _media_id(media)

    return mapping


def resolve_anilist_id(
    record: Any,
    mal_to_anilist: Optional[Mapping[int, int]] = None,
) -> Optional[int]:
    """Return the AniList ID for *record*, or ``None`` if unresolved."""
    direct = _record_anilist_id(record)
    if direct is not None:
        return direct
    if mal_to_anilist is not None:
        mal_id = _record_mal_id(record)
        if mal_id is not None:
            return _as_int(mal_to_anilist.get(mal_id))
    return None


# ── Card building ─────────────────────────────────────────────────────────


class _UnionFind:
    def __init__(self) -> None:
        self.parent: dict[int, int] = {}

    def add(self, value: int) -> None:
        self.parent.setdefault(value, value)

    def find(self, value: int) -> int:
        self.add(value)
        root = value
        while self.parent[root] != root:
            root = self.parent[root]
        while self.parent[value] != value:
            parent = self.parent[value]
            self.parent[value] = root
            value = parent
        return root

    def union(self, left: int, right: int) -> None:
        left_root = self.find(left)
        right_root = self.find(right)
        if left_root != right_root:
            self.parent[right_root] = left_root


def _pseudo_record(media: Mapping[str, Any]) -> dict[str, Any]:
    """Build a record-like dict from a cached media object (ID-only mode)."""
    media_id = _media_id(media)
    return {
        "id": media_id,
        "anilist_id": media_id,
        "mal_id": _as_int(media.get("idMal")),
        "title": _media_title(media),
        "episodes": _media_episodes(media),
        "format": _media_format(media),
        "season": "",
        "season_year": None,
        "aired_from": _media_dates(media)[0],
        "aired_to": _media_dates(media)[1],
    }


def air_date(media: Mapping[str, Any]) -> tuple[int, int, int]:
    """Return AniList's startDate as a sortable ``(year, month, day)`` tuple."""
    return _air_tuple(media)


def _make_card(
    members: Sequence[Mapping[str, Any]],
    *,
    combined: bool,
) -> dict[str, Any]:
    if not members:
        return {}
    ordered = sorted(members, key=lambda member: _air_tuple(member))
    # Prefer the earliest season for the display title; if dates are missing,
    # preserve the supplied order.
    title = next(
        (str(member.get("title") or "") for member in ordered if member.get("title")),
        "Untitled media",
    )
    ids = [
        int(member["anilist_id"])
        for member in ordered
        if member.get("anilist_id") is not None
    ]
    if not ids:
        ids = [int(member["record_id"]) for member in ordered if member.get("record_id") is not None]
    episodes = sum(int(member.get("episodes") or 0) for member in ordered)
    record_ids = [
        int(member["record_id"])
        for member in ordered
        if member.get("record_id") is not None
    ]
    return {
        "title": title,
        "ids": ids,
        "episodes": episodes,
        "total_episodes": episodes,
        "combined": combined,
        "season_count": len(ordered),
        "members": [dict(member) for member in ordered],
        "record_ids": record_ids,
        "record_id": record_ids[0] if record_ids else None,
        "media_type": "anime",
    }


def _split_library(
    library: Any,
) -> tuple[list[Any], bool]:
    """Return (records, ids_only).

    Accepts a list of model/dict records, a single record, or a list of AniList
    IDs (the original helper's signature).
    """
    if library is None:
        return [], False
    if isinstance(library, Mapping):
        return [library], False
    if isinstance(library, (str, int, float)):
        return [_pseudo_record({"id": _as_int(library), "title": "", "episodes": 0, "format": ""})], False
    items = list(library)
    if not items:
        return [], False
    if all(isinstance(item, (int, float)) and not isinstance(item, bool) for item in items):
        return [], True
    # A mix is treated as records; convert bare IDs to pseudo records.
    converted: list[Any] = []
    for item in items:
        if isinstance(item, (int, float)) and not isinstance(item, bool):
            converted.append(_pseudo_record({"id": _as_int(item), "title": "", "episodes": 0, "format": ""}))
        else:
            converted.append(item)
    return converted, False


def build_cards(
    library: Any,
    cache: Mapping[int, Any] | Mapping[str, Any],
    *,
    mal_to_anilist: Optional[Mapping[int, int]] = None,
) -> list[dict[str, Any]]:
    """Build display cards from library records and an AniList relations cache.

    Parameters
    ----------
    library:
        A list of :class:`~animevault.models.anime.Anime` /
        :class:`~animevault.models.literature.Literature` objects (or dicts),
        a single record, or a list of AniList IDs for backwards compatibility.
    cache:
        AniList media objects keyed by AniList ID.  JSON string keys are
        accepted and converted to integers.

    Records that have no AniList ID or whose ID is not in *cache* are kept as
    individual cards.  Only series formats (``TV``, ``TV_SHORT``, ``ONA``)
    participate in a combined card; movies/OVAs/specials always stay separate.
    """
    cache_map = _normalise_cache(cache)
    records, ids_only = _split_library(library)
    if ids_only:
        # ID-only callers cannot know formats for IDs missing from the cache;
        # preserve the original "skip missing IDs" behaviour.
        records = [
            _pseudo_record(cache_map[value])
            for value in (int(value) for value in library if _as_int(value) is not None)
            if value in cache_map
        ]

    mapping = mal_to_anilist or {}
    prepared: list[tuple[Any, Optional[Mapping[str, Any]], Optional[int]]] = []
    seen_record_ids: set[int] = set()
    for record in records:
        record_id = _record_id(record)
        if record_id is not None:
            if record_id in seen_record_ids:
                continue
            seen_record_ids.add(record_id)

        anilist_id = _record_anilist_id(record)
        if anilist_id is None and mapping:
            mal_id = _record_mal_id(record)
            if mal_id is not None:
                anilist_id = _as_int(mapping.get(mal_id))
        media = cache_map.get(anilist_id) if anilist_id is not None else None
        prepared.append((record, media, anilist_id))

    series_by_id: dict[int, tuple[Any, Mapping[str, Any], int]] = {}
    non_series: list[tuple[Any, Optional[Mapping[str, Any]], Optional[int]]] = []
    for record, media, anilist_id in prepared:
        if anilist_id is None or media is None:
            # No usable ID/cache entry: still visible as its own card.
            non_series.append((record, media, anilist_id))
            continue
        fmt = _media_format(media) or _record_format(record)
        if fmt in SERIES:
            series_by_id[anilist_id] = (record, media, anilist_id)
        else:
            non_series.append((record, media, anilist_id))

    union_find = _UnionFind()
    for series_id in series_by_id:
        union_find.add(series_id)

    # Walk relation components from every series.  Non-series IDs are part of
    # the graph (so a movie between seasons still connects them) but are never
    # members of the combined card.
    for start in list(series_by_id):
        stack = [start]
        seen_local = {start}
        while stack:
            current = stack.pop()
            media = cache_map.get(current)
            if media is None:
                continue
            for linked_id in linked_ids(media):
                if linked_id not in cache_map:
                    continue
                union_find.add(linked_id)
                union_find.union(start, linked_id)
                if linked_id not in seen_local:
                    seen_local.add(linked_id)
                    stack.append(linked_id)

    components: dict[int, list[int]] = {}
    for series_id in series_by_id:
        components.setdefault(union_find.find(series_id), []).append(series_id)

    cards: list[dict[str, Any]] = []
    emitted_components: set[int] = set()
    for record, media, anilist_id in prepared:
        if anilist_id is None or media is None:
            cards.append(_make_card([_summary(record, media)], combined=False))
            continue
        fmt = _media_format(media) or _record_format(record)
        if fmt not in SERIES:
            cards.append(_make_card([_summary(record, media)], combined=False))
            continue

        root = union_find.find(anilist_id)
        if root in emitted_components:
            continue
        emitted_components.add(root)
        members = [
            series_by_id[member_id]
            for member_id in components.get(root, [])
        ]
        summaries = [_summary(record, media) for record, media, _ in members]
        cards.append(_make_card(summaries, combined=len(members) >= 2))

    return cards


def make_card(members: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Backward-compatible helper: one card from media objects.

    Keeps the original three-key shape for callers that only need it; use
    :func:`build_cards` for member lists and season metadata.
    """
    if not members:
        return {}
    ordered = sorted(members, key=_air_tuple)
    title = _media_title(ordered[0]) or "Untitled media"
    return {
        "title": title,
        "ids": [_media_id(media) for media in ordered if _media_id(media) is not None],
        "episodes": sum(_media_episodes(media) for media in ordered),
    }