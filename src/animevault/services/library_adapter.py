"""Adapters between AnimeVault library records and recommendation inputs."""

from __future__ import annotations

import json
from typing import Any, Iterable

from animevault.models.literature import Literature


_STATUS_MAP = {
    "plan_to_watch": "plan to watch",
    "planned": "plan to watch",
    "plan to watch": "plan to watch",
    "watching": "watching",
    "active": "watching",
    "in progress": "watching",
    "completed": "completed",
    "done": "completed",
    "on_hold": "on hold",
    "hold": "on hold",
    "on hold": "on hold",
    "dropped": "dropped",
}

_ANIME_MEDIA_TYPES = {"", "anime", "tv", "tv_short", "movie", "ova", "ona", "special", "music"}
_LITERATURE_TYPES = {"manga", "manhwa", "manhua", "novel", "light_novel", "one_shot", "doujinshi"}


def _get(record: Any, key: str, default: Any = None) -> Any:
    """Read a field from either a dictionary or an Anime model."""
    if isinstance(record, dict):
        return record.get(key, default)
    return getattr(record, key, default)


def _as_list(value: Any) -> list[str]:
    """Normalize metadata collections into a deduplicated list of strings."""
    if value is None:
        return []

    if isinstance(value, str):
        text = value.strip()
        if not text:
            return []
        if text.startswith("["):
            try:
                parsed = json.loads(text)
                if isinstance(parsed, list):
                    value = parsed
            except (ValueError, TypeError):
                pass
        if isinstance(value, str):
            items = [part.strip() for part in value.split(",") if part.strip()]
            return list(dict.fromkeys(items))

    if isinstance(value, (list, tuple, set)):
        items = []
        for item in value:
            if isinstance(item, dict):
                name = str(item.get("name") or "").strip()
                if name:
                    items.append(name)
            elif item is not None:
                text = str(item).strip()
                if text:
                    items.append(text)
        return list(dict.fromkeys(items))

    return []


def _as_int(value: Any) -> int | None:
    """Safely convert a provider ID or numeric field to int, or None."""
    if value is None or value == "" or isinstance(value, bool):
        return None
    try:
        num = int(value)
        return num if num > 0 else None
    except (TypeError, ValueError):
        return None


def _as_nonneg_int(value: Any) -> int:
    """Safely convert episode/watched counts to a non-negative int."""
    if value is None or value == "" or isinstance(value, bool):
        return 0
    try:
        return max(0, int(value))
    except (TypeError, ValueError):
        return 0


def _as_float(value: Any) -> float | None:
    """Safely convert a score to float, or None."""
    if value is None or value == "" or isinstance(value, bool):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _is_literature(record: Any) -> bool:
    """Return True if the record represents Literature (manga/manhwa/manhua)."""
    if isinstance(record, Literature):
        return True

    category = str(_get(record, "category", "") or "").strip().lower()
    if category in _LITERATURE_TYPES:
        return True

    media_type = str(_get(record, "media_type", "") or "").strip().lower()
    if media_type in _LITERATURE_TYPES:
        return True

    return False


def row_from_anime(record: Any) -> dict[str, Any] | None:
    """Convert one AnimeVault record to recommendation-model input.

    AniList and MyAnimeList identifiers remain strictly separate.
    Literature records are excluded from anime recommendations.
    """
    if record is None or _is_literature(record):
        return None

    raw_media_type = str(_get(record, "media_type", "") or "").strip()
    media_type_lower = raw_media_type.lower()
    if media_type_lower not in _ANIME_MEDIA_TYPES:
        return None

    title = str(_get(record, "title", "") or "").strip()
    if not title:
        return None

    raw_status = str(_get(record, "status", "") or "").strip().lower()
    status = _STATUS_MAP.get(raw_status, raw_status.replace("_", " "))

    raw_tier = _get(record, "tier")
    tier = str(raw_tier).strip().upper() if raw_tier not in (None, "") else None

    fmt = raw_media_type or str(_get(record, "format", "") or "").strip()

    return {
        "title": title,
        "title_ja": str(_get(record, "title_ja", "") or "").strip(),
        "anilist_id": _as_int(_get(record, "anilist_id")),
        "mal_id": _as_int(_get(record, "mal_id")),
        "genres": _as_list(_get(record, "genres")),
        "studios": _as_list(_get(record, "studios")),
        "format": fmt,
        "year": _as_int(_get(record, "season_year") if _get(record, "season_year") is not None else _get(record, "year")),
        "episodes": _as_nonneg_int(_get(record, "episodes")),
        "watched": _as_nonneg_int(_get(record, "episodes_watched") if _get(record, "episodes_watched") is not None else _get(record, "watched")),
        "status": status,
        "tier": tier,
        "favorite": bool(_get(record, "favorite", False)),
        "score": _as_float(_get(record, "score")),
        "synopsis": str(_get(record, "synopsis", "") or "").strip(),
        "poster": str(_get(record, "poster_url") or _get(record, "poster") or "").strip(),
        "poster_path": str(_get(record, "poster_path", "") or "").strip(),
        "completed_date": str(_get(record, "completed_date", "") or "").strip(),
    }


def library_to_rows(records: Iterable[Any]) -> list[dict[str, Any]]:
    """Convert a collection of AnimeVault records into model inputs."""
    rows: list[dict[str, Any]] = []
    for record in records or []:
        row = row_from_anime(record)
        if row is not None:
            rows.append(row)
    return rows


def owned_provider_ids(records: Iterable[Any]) -> dict[str, set[int]]:
    """Collect owned anime provider IDs without mixing identifier namespaces."""
    result: dict[str, set[int]] = {
        "anilist": set(),
        "mal": set(),
    }

    for record in records or []:
        if record is None or _is_literature(record):
            continue
        anilist_id = _as_int(_get(record, "anilist_id"))
        mal_id = _as_int(_get(record, "mal_id"))

        if anilist_id is not None:
            result["anilist"].add(anilist_id)
        if mal_id is not None:
            result["mal"].add(mal_id)

    return result
