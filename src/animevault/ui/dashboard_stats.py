"""Pure-Python stats for the AnimeVault dashboard (no Qt imports, easy to test).

Each record may be a dict or an object with these (all optional) fields:
id, title, media_type (anime|manga|manhwa|manhua), format, status, tier,
favorite, progress, total, genres, studios, authors, artists (list[str]), year, score,
first_date, last_date, completed_date (ISO strings or date objects).
"""
from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Mapping
from datetime import date, datetime, timedelta

MEDIA = ("anime", "manga", "manhwa", "manhua", "unknown")
STATUSES = (("planned", "Planned"), ("active", "In progress"), ("done", "Completed"),
            ("hold", "On hold"), ("dropped", "Dropped"), ("unknown", "Unknown"))
TIER_ORDER = ("SSS", "SS", "S", "A", "B", "C", "D", "E", "F")
DATE_FIELDS = (("first_date", "Started"), ("last_date", "Last progress"), ("completed_date", "Completed"))
DATE_WINDOWS = {"30d": 30, "90d": 90, "365d": 365}
RADIAL_LIMIT = 10
RADIAL_DIMENSIONS = (
    ("media", "Media"),
    ("status", "Status"),
    ("format", "Format"),
    ("genre", "Genre"),
    ("year", "Year"),
    ("tier", "Tier"),
    ("rating", "Rating"),
    ("completion", "Completion"),
    ("favorite", "Favorite"),
    ("studio", "Studio"),
    ("author", "Author"),
    ("artist", "Artist"),
    ("activity", "Activity"),
)
RADIAL_RANKINGS = (
    ("title_asc", "Title A-Z"),
    ("title_desc", "Title Z-A"),
    ("highest_score", "Highest rating"),
    ("lowest_score", "Lowest rating"),
    ("most_progress", "Most progress"),
    ("least_progress", "Least progress"),
    ("recent_activity", "Most recent activity"),
)
_FILTER_KEYS = {
    "media", "status", "format", "genre", "dates", "year", "activity_type",
    "tier", "rating", "completion", "favorite", "studio", "author", "artist",
    "activity_event", "query", "ranking",
}
_MULTI_VALUE_KEYS = {"genre", "studio", "author", "artist"}

_ALIASES = {
    "planned": "planned", "plan to watch": "planned", "plan to read": "planned", "planning": "planned",
    "active": "active", "in progress": "active", "watching": "active", "reading": "active",
    "current": "active", "rewatching": "active", "rereading": "active", "repeating": "active",
    "done": "done", "completed": "done",
    "hold": "hold", "on hold": "hold", "paused": "hold",
    "dropped": "dropped",
}


def _get(rec, key, default=None):
    value = rec.get(key, default) if isinstance(rec, Mapping) else getattr(rec, key, default)
    return default if value is None else value


def norm_status(value) -> str:
    return _ALIASES.get(str(value or "").strip().lower().replace("_", " "), "unknown")


def norm_media(value) -> str:
    v = str(value or "").strip().lower()
    return v if v in MEDIA[:-1] else "unknown"


def parse_date(value):
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value)[:10])
    except (TypeError, ValueError):
        return None


def _fmt(rec) -> str:
    return str(_get(rec, "format", "") or "Unknown").strip().upper() or "UNKNOWN"


def normalize_dashboard_filters(filters) -> dict:
    """Validate bridge filters while preserving scalar and multi-value selections."""
    if not isinstance(filters, Mapping):
        raise ValueError("Dashboard filters must be an object")

    normalized = {}
    for key, value in filters.items():
        if key not in _FILTER_KEYS:
            continue
        if key in _MULTI_VALUE_KEYS and isinstance(value, (list, tuple)):
            if len(value) > 100 or any(not isinstance(item, str) for item in value):
                raise ValueError(f"Invalid values for dashboard filter: {key}")
            normalized[key] = list(dict.fromkeys(item.strip() for item in value if item.strip()))
        elif isinstance(value, str) and len(value) <= 200:
            normalized[key] = value.strip()
        else:
            raise ValueError(f"Invalid value for dashboard filter: {key}")
    return normalized


def _selected_values(value):
    if isinstance(value, (list, tuple, set)):
        return {str(item) for item in value}
    return {str(value)}


def _tag_values(rec, key):
    raw_values = _get(rec, key, []) or []
    if isinstance(raw_values, str):
        raw_values = [raw_values]
    return list(dict.fromkeys(
        str(value).strip() for value in raw_values if str(value).strip()
    ))


def _rating_bucket(rec) -> str:
    try:
        raw = _get(rec, "score")
        score = float(raw)
    except (TypeError, ValueError, OverflowError):
        return "unrated"
    if raw in (None, "") or score <= 0 or score > 10:
        return "unrated"
    if score <= 2:
        return "0-2"
    if score <= 4:
        return "2-4"
    if score <= 6:
        return "4-6"
    if score <= 8:
        return "6-8"
    return "8-10"


def _completion_bucket(rec) -> str:
    try:
        total = int(_get(rec, "total"))
        progress = max(0, int(_get(rec, "progress", 0) or 0))
    except (TypeError, ValueError, OverflowError):
        return "unknown"
    if total <= 0:
        return "unknown"
    if progress <= 0:
        return "not_started"
    if progress >= total:
        return "complete"
    return "in_progress"


def _activity_types(rec, filters=None, now=None):
    current_date = (now or datetime.now()).date()
    days = DATE_WINDOWS.get((filters or {}).get("dates", "all"))
    cutoff = current_date - timedelta(days=days - 1) if days else None
    return [
        event_type
        for field, event_type in (
            ("first_date", "started"),
            ("last_date", "last_progress"),
            ("completed_date", "completed"),
        )
        if (
            (event_date := parse_date(_get(rec, field)))
            and event_date <= current_date
            and (cutoff is None or event_date >= cutoff)
        )
    ]


def _query_blob(rec) -> str:
    """Free-text search text shared by the dashboard bridge and the library."""
    parts = [
        _get(rec, "title", ""),
        _get(rec, "media_type", ""),
        _get(rec, "format", ""),
        _get(rec, "status", ""),
        _get(rec, "tier", ""),
        _get(rec, "origin", "") or _get(rec, "origin_country", ""),
        _get(rec, "source_provider", ""),
    ]
    for key in ("genres", "studios", "authors", "artists"):
        parts.extend(_tag_values(rec, key))
    return " ".join(str(part) for part in parts if part).casefold()


def _keep(rec, f, now=None) -> bool:
    media = f.get("media", "all")
    if media != "all" and norm_media(_get(rec, "media_type")) != media:
        return False
    status = f.get("status", "all")
    if status != "all" and norm_status(_get(rec, "status")) != status:
        return False
    format_value = f.get("format", "all")
    if format_value != "all" and _fmt(rec) != format_value:
        return False
    for key in ("genre", "studio", "author", "artist"):
        selected = f.get(key, "all")
        if selected == "all":
            continue
        selected_values = _selected_values(selected)
        media = norm_media(_get(rec, "media_type"))
        not_applicable = (
            key == "studio" and media != "anime"
        ) or (
            key in {"author", "artist"} and media == "anime"
        )
        if "__not_applicable__" in selected_values and not_applicable:
            continue
        values = _tag_values(rec, "genres" if key == "genre" else f"{key}s")
        if "__missing__" in selected_values and not values:
            continue
        if not selected_values.intersection(values):
            return False

    year = f.get("year", "all")
    if year != "all":
        value = _get(rec, "year")
        if year == "__missing__":
            if value not in (None, ""):
                return False
        elif str(value) != str(year):
            return False

    tier = f.get("tier", "all")
    if tier != "all":
        raw_tier = str(_get(rec, "tier", "") or "").strip().upper()
        normalized_tier = raw_tier if raw_tier in TIER_ORDER else "unranked"
        if normalized_tier != tier:
            return False

    rating = f.get("rating", "all")
    if rating != "all" and _rating_bucket(rec) != rating:
        return False

    completion = f.get("completion", "all")
    if completion != "all" and _completion_bucket(rec) != completion:
        return False

    favorite = f.get("favorite", "all")
    if favorite != "all" and bool(_get(rec, "favorite", False)) != (favorite == "yes"):
        return False

    activity_event = f.get("activity_event", "all")
    if activity_event != "all":
        activity_types = _activity_types(rec, f, now)
        if activity_event == "__missing__":
            if activity_types:
                return False
        elif activity_event not in activity_types:
            return False

    query = str(f.get("query", "") or "").strip().casefold()
    if query and query not in _query_blob(rec):
        return False
    return True


def filter_dashboard_records(records, filters=None) -> list:
    """Return records matching the same validated query used by dashboard analytics."""
    normalized = normalize_dashboard_filters({} if filters is None else filters)
    return [record for record in records if _keep(record, normalized)]


def _dimension_values(rec, key, filters=None, now=None):
    if key in {"genre", "studio", "author", "artist"}:
        media = norm_media(_get(rec, "media_type"))
        if (key == "studio" and media != "anime") or (
            key in {"author", "artist"} and media == "anime"
        ):
            return [("__not_applicable__", "Not applicable")]
        values = _tag_values(rec, "genres" if key == "genre" else f"{key}s")
        return [(value, value) for value in values] or [("__missing__", "Unknown")]
    if key == "activity":
        labels = {
            "started": "Started",
            "last_progress": "Last progress",
            "completed": "Completed",
        }
        return [(value, labels[value]) for value in _activity_types(rec, filters, now)]
    if key == "media":
        value = norm_media(_get(rec, "media_type"))
        return [(value, value.title())]
    if key == "status":
        value = norm_status(_get(rec, "status"))
        return [(value, dict(STATUSES)[value])]
    if key == "format":
        value = _fmt(rec)
        return [(value, value.title() if value.islower() else value)]
    if key == "year":
        value = _get(rec, "year")
        return [(str(value), str(value))] if value not in (None, "") else [
            ("__missing__", "Unknown")
        ]
    if key == "tier":
        value = str(_get(rec, "tier", "") or "").strip().upper()
        value = value if value in TIER_ORDER else "unranked"
        return [(value, value if value != "unranked" else "Unassigned")]
    if key == "rating":
        value = _rating_bucket(rec)
        labels = {
            "0-2": "0-2",
            "2-4": ">2-4",
            "4-6": ">4-6",
            "6-8": ">6-8",
            "8-10": ">8-10",
            "unrated": "Not rated",
        }
        return [(value, labels[value])]
    if key == "completion":
        value = _completion_bucket(rec)
        labels = {
            "not_started": "Not started",
            "in_progress": "In progress",
            "complete": "Complete",
            "unknown": "Unknown",
        }
        return [(value, labels[value])]
    if key == "favorite":
        value = "yes" if _get(rec, "favorite", False) else "no"
        return [(value, "Favorite" if value == "yes" else "Not favorite")]
    return []


def _radial_dimensions(rows, filters, now):
    if not rows:
        return []
    available = ["media", "status", "format", "genre", "year", "tier"]
    if any(norm_media(_get(record, "media_type")) == "anime" for record in rows):
        available.extend(("rating", "studio"))
    if any(norm_media(_get(record, "media_type")) != "anime" for record in rows):
        available.extend(("author", "artist"))
    if any(_get(record, "total") not in (None, "", 0, "0") for record in rows):
        available.append("completion")
    if any(bool(_get(record, "favorite", False)) for record in rows):
        available.append("favorite")
    if any(_activity_types(record, filters, now) for record in rows):
        available.append("activity")

    dimensions = []
    for key in available:
        filter_key = "activity_event" if key == "activity" else key
        if filters.get(filter_key, "all") != "all":
            continue
        groups = defaultdict(set)
        labels = {}
        for index, record in enumerate(rows):
            for value, label in _dimension_values(record, key, filters, now):
                groups[value].add(index)
                labels[value] = label
        if len(groups) < 2:
            continue
        sorted_groups = sorted(
            groups.items(),
            key=lambda item: (-len(item[1]), labels[item[0]].casefold()),
        )
        if len(sorted_groups) > RADIAL_LIMIT:
            visible = sorted_groups[:RADIAL_LIMIT - 1]
            remaining = sorted_groups[RADIAL_LIMIT - 1:]
            other_records = set().union(*(record_ids for _, record_ids in remaining))
            other_values = [value for value, _ in remaining]
            sorted_groups = [
                *visible,
                ("__other__", other_records),
            ]
            labels["__other__"] = "Other"
        else:
            other_values = []

        total_memberships = sum(len(record_ids) for _, record_ids in sorted_groups)
        segments = []
        for value, record_ids in sorted_groups:
            segment_value = other_values if value == "__other__" else value
            count = len(record_ids)
            segments.append({
                "key": f"{key}:{value}",
                "label": labels[value],
                "value": segment_value,
                "count": count,
                "percent": round(count * 100 / len(rows), 1),
                "share": round(count * 100 / total_memberships, 1) if total_memberships else 0,
            })
        dimensions.append({
            "key": key,
            "label": dict(RADIAL_DIMENSIONS)[key],
            "overlap": key in {"genre", "studio", "author", "artist", "activity"},
            "segments": segments,
        })
    return dimensions


def _progress_ratio(rec):
    try:
        total = int(_get(rec, "total"))
        progress = max(0, int(_get(rec, "progress", 0) or 0))
    except (TypeError, ValueError, OverflowError):
        return None
    return min(progress, total) / total if total > 0 else None


def _record_score(rec):
    if norm_media(_get(rec, "media_type")) != "anime":
        return None
    try:
        score = float(_get(rec, "score"))
    except (TypeError, ValueError, OverflowError):
        return None
    return score if 0 < score <= 10 else None


def _ranked_titles(rows, ranking):
    if ranking == "title_desc":
        ordered = sorted(rows, key=lambda record: str(_get(record, "title", "")).casefold(), reverse=True)
    elif ranking == "highest_score":
        ordered = sorted(rows, key=lambda record: (
            _record_score(record) is None,
            -(_record_score(record) or 0),
            str(_get(record, "title", "")).casefold(),
        ))
    elif ranking == "lowest_score":
        ordered = sorted(rows, key=lambda record: (
            _record_score(record) is None,
            _record_score(record) or float("inf"),
            str(_get(record, "title", "")).casefold(),
        ))
    elif ranking in {"most_progress", "least_progress"}:
        reverse = ranking == "most_progress"
        ordered = sorted(rows, key=lambda record: (
            _progress_ratio(record) is None,
            -(_progress_ratio(record) or 0) if reverse else (_progress_ratio(record) or 0),
            str(_get(record, "title", "")).casefold(),
        ))
    elif ranking == "recent_activity":
        ordered = sorted(rows, key=lambda record: max(
            (str(_get(record, field, "") or "") for field, _ in DATE_FIELDS),
            default="",
        ), reverse=True)
    else:
        ordered = sorted(rows, key=lambda record: str(_get(record, "title", "")).casefold())
    return [
        {
            "id": _get(record, "id"),
            "title": str(_get(record, "title", "") or ""),
            "media": norm_media(_get(record, "media_type")),
            "score": _record_score(record),
            "progress": _get(record, "progress"),
            "total": _get(record, "total"),
        }
        for record in ordered[:12]
    ]


def _radial_data(rows, all_records, filters, now):
    ranking = filters.get("ranking", "title_asc")
    valid_rankings = {key for key, _ in RADIAL_RANKINGS}
    if ranking not in valid_rankings:
        ranking = "title_asc"
    rankings = [("title_asc", "Title A-Z"), ("title_desc", "Title Z-A")]
    if any(_record_score(record) is not None for record in rows):
        rankings.extend((("highest_score", "Highest rating"), ("lowest_score", "Lowest rating")))
    if any(_progress_ratio(record) is not None for record in rows):
        rankings.extend((("most_progress", "Most progress"), ("least_progress", "Least progress")))
    if any(_activity_types(record) for record in rows):
        rankings.append(("recent_activity", "Most recent activity"))
    return {
        "count": len(rows),
        "allCount": len(all_records),
        "dimensions": _radial_dimensions(rows, filters, now),
        "ranking": ranking,
        "rankings": [{"value": key, "label": label} for key, label in rankings],
        "titles": _ranked_titles(rows, ranking),
    }


def _sum_field(records, key):
    total = 0
    for record in records:
        try:
            value = _get(record, key)
            if value not in (None, ""):
                number = int(value)
                if number >= 0:
                    total += number
        except (TypeError, ValueError, OverflowError):
            continue
    return total



# ── Phase 1 reference-widget metrics ──────────────────────────────────────
# These helpers extend the pure analytics layer with the metrics used by the
# 26-widget dashboard reference.  They never invent values: missing metadata
# produces an explicit unknown/zero bucket and the UI labels it as unavailable.

MEDIA_LABELS = {"anime": "Anime", "manga": "Manga", "manhwa": "Manhwa", "manhua": "Manhua"}
STATUS_WIDGET_ORDER = ("planned", "hold", "done", "dropped", "active")
TIER_NUMBERS = {"SSS": 10, "SS": 9, "S": 8, "A": 7, "B": 6, "C": 5, "D": 4, "E": 3, "F": 2}
PRINT_MEDIA = {"manga", "manhwa", "manhua"}


def _as_int(value, default=0):
    try:
        if value in (None, ""):
            return default
        return int(float(value))
    except (TypeError, ValueError, OverflowError):
        return default


def _tier_key(rec):
    raw = str(_get(rec, "tier", "") or "").strip().upper()
    return raw if raw in TIER_NUMBERS else None


def _media_type(rec):
    return norm_media(_get(rec, "media_type"))


def _status_key(rec):
    return norm_status(_get(rec, "status"))


def _record_total(rec):
    return max(0, _as_int(_get(rec, "total", 0)))


def _record_progress(rec):
    return max(0, _as_int(_get(rec, "progress", 0)))


def _record_tags(rec, key):
    raw = _get(rec, key, []) or []
    if isinstance(raw, str):
        raw = [raw]
    return list(dict.fromkeys(str(value).strip() for value in raw if str(value).strip()))


def _media_counts(rows):
    counts = Counter(_media_type(rec) for rec in rows)
    return [{"key": key, "label": MEDIA_LABELS[key], "count": counts[key]}
            for key in ("anime", "manga", "manhwa", "manhua")]


def _status_counts(rows):
    counts = Counter(_status_key(rec) for rec in rows)
    labels = {
        "planned": "Plan to Watch", "hold": "On Hold", "done": "Completed",
        "dropped": "Dropped", "active": "Watching", "unknown": "Unknown",
    }
    result = [{"key": key, "label": labels[key], "count": counts[key]}
              for key in STATUS_WIDGET_ORDER]
    if counts["unknown"]:
        result.append({"key": "unknown", "label": labels["unknown"], "count": counts["unknown"]})
    return result


def _tiers_all(rows):
    counts = Counter(_tier_key(rec) for rec in rows if _tier_key(rec))
    return [{"tier": tier, "count": counts[tier]} for tier in TIER_ORDER]


def _top_tags(rows, key, limit):
    counts = Counter()
    for rec in rows:
        counts.update(set(_record_tags(rec, key)))
    return [{"label": label, "count": counts[label]} for label, _ in counts.most_common(limit)]


def _genre_tier(rows):
    stats = {}
    for rec in rows:
        tier = _tier_key(rec)
        for genre in set(_record_tags(rec, "genres")):
            entry = stats.setdefault(genre, {"count": 0, "tiered": 0, "tier_sum": 0, "s_plus": 0})
            entry["count"] += 1
            if tier:
                entry["tiered"] += 1
                entry["tier_sum"] += TIER_NUMBERS[tier]
                if tier in {"SSS", "SS", "S"}:
                    entry["s_plus"] += 1
    result = []
    for genre, entry in stats.items():
        result.append({
            "label": genre,
            "count": entry["count"],
            "tieredCount": entry["tiered"],
            "avgTier": round(entry["tier_sum"] / entry["tiered"], 2) if entry["tiered"] else None,
            "sPlus": entry["s_plus"],
        })
    result.sort(key=lambda item: (-item["count"], item["label"].casefold()))
    return result[:12]


def _studio_rows(rows, limit=10):
    counts = Counter()
    for rec in rows:
        if _media_type(rec) != "anime":
            continue
        counts.update(set(_record_tags(rec, "studios")))
    return [{"label": label, "count": counts[label]} for label, _ in counts.most_common(limit)]


def _season_rows(rows):
    counts = Counter()
    for rec in rows:
        if _media_type(rec) != "anime":
            continue
        season = str(_get(rec, "season", "") or "").strip().title()
        if season:
            counts[season] += 1
    return [{"key": season.lower(), "label": season, "count": counts[season]}
            for season in ("Winter", "Spring", "Summer", "Fall")]


def _progress_buckets(rows):
    labels = ["0%", "1–25%", "26–50%", "51–75%", "76–99%", "100%"]
    counts = [0] * 6
    unknown = 0
    for rec in rows:
        total = _record_total(rec)
        if total <= 0:
            unknown += 1
            continue
        progress = min(_record_progress(rec), total)
        ratio = progress / total
        if ratio <= 0:
            counts[0] += 1
        elif ratio <= 0.25:
            counts[1] += 1
        elif ratio <= 0.5:
            counts[2] += 1
        elif ratio <= 0.75:
            counts[3] += 1
        elif ratio < 1:
            counts[4] += 1
        else:
            counts[5] += 1
    return {
        "buckets": [{"key": str(index), "label": labels[index], "count": counts[index]}
                    for index in range(6)],
        "known": sum(counts),
        "unknown": unknown,
    }


def _marathon_rows(rows):
    anime = sorted(
        (rec for rec in rows if _media_type(rec) == "anime" and _record_total(rec) > 0),
        key=lambda rec: (_record_total(rec), _record_progress(rec)),
        reverse=True,
    )[:10]
    reading = sorted(
        (rec for rec in rows if _media_type(rec) in PRINT_MEDIA and _record_total(rec) > 0),
        key=lambda rec: (_record_total(rec), _record_progress(rec)),
        reverse=True,
    )[:10]
    return {
        "anime": [{
            "title": str(_get(rec, "title", "") or ""),
            "episodes": _record_total(rec),
            "watched": _record_progress(rec),
            "tier": _tier_key(rec) or "—",
            "media": "Anime",
        } for rec in anime],
        "reading": [{
            "title": str(_get(rec, "title", "") or ""),
            "chapters": _record_total(rec),
            "read": _record_progress(rec),
            "tier": _tier_key(rec) or "—",
            "media": MEDIA_LABELS.get(_media_type(rec), _media_type(rec).title()),
        } for rec in reading],
    }


def _origin_rows(rows):
    counts = Counter()
    missing = 0
    for rec in rows:
        if _media_type(rec) == "anime":
            # Anime origin country is not a tracked field in the library model.
            continue
        origin = str(_get(rec, "origin", "") or _get(rec, "origin_country", "") or "").strip()
        if origin:
            counts[origin.upper()] += 1
        else:
            missing += 1
    return {"items": [{"key": key, "label": key, "count": counts[key]} for key, _ in counts.most_common(12)],
            "missing": missing}


def _source_rows(rows):
    counts = Counter()
    missing = 0
    for rec in rows:
        source = str(_get(rec, "source_provider", "") or _get(rec, "source", "") or "").strip()
        if source:
            counts[source] += 1
        else:
            missing += 1
    return {"items": [{"key": key, "label": key, "count": counts[key]} for key, _ in counts.most_common(12)],
            "missing": missing}


def _rewatch_rows(rows):
    counts = [0, 0, 0, 0]
    for rec in rows:
        counts[min(3, max(0, _as_int(_get(rec, "rewatches", 0))))] += 1
    return [
        {"key": "0", "label": "0x (First)", "count": counts[0]},
        {"key": "1", "label": "1x Rewatch", "count": counts[1]},
        {"key": "2", "label": "2x Rewatch", "count": counts[2]},
        {"key": "3+", "label": "3x+ Rewatch", "count": counts[3]},
    ]


def _runtime_rows(rows):
    labels = ["<15m", "15–22m", "23–25m", "26–40m", "41–114m", "115m+"]
    counts = [0] * 6
    unknown = 0
    for rec in rows:
        if _media_type(rec) != "anime":
            continue
        duration = _as_int(_get(rec, "duration", 0))
        if duration <= 0:
            unknown += 1
            continue
        if duration < 15:
            index = 0
        elif duration <= 22:
            index = 1
        elif duration <= 25:
            index = 2
        elif duration <= 40:
            index = 3
        elif duration <= 114:
            index = 4
        else:
            index = 5
        counts[index] += 1
    return {
        "buckets": [{"key": str(index), "label": labels[index], "count": counts[index]}
                    for index in range(6)],
        "total": sum(counts),
        "unknown": unknown,
    }


def _lifecycle_rows(rows):
    def status_text(rec):
        return str(_get(rec, "pub_status", "") or _get(rec, "airing_status", "") or "").lower()

    def anime_finished(rec):
        return _status_key(rec) == "done"

    def anime_airing(rec):
        text = status_text(rec)
        if "finished" in text or "complete" in text:
            return False
        if "ongoing" in text or "airing" in text or "releasing" in text:
            return True
        return _status_key(rec) == "active"

    def print_completed(rec):
        text = status_text(rec)
        if "finished" in text or "complete" in text:
            return True
        return _status_key(rec) == "done"

    def print_ongoing(rec):
        text = status_text(rec)
        if "finished" in text or "complete" in text:
            return False
        if "ongoing" in text or "publishing" in text or "serialized" in text:
            return True
        return _status_key(rec) == "active"

    anime = [rec for rec in rows if _media_type(rec) == "anime"]
    print_records = [rec for rec in rows if _media_type(rec) in PRINT_MEDIA]
    return {
        "animeFinished": sum(1 for rec in anime if anime_finished(rec)),
        "animeAiring": sum(1 for rec in anime if anime_airing(rec)),
        "printOngoing": sum(1 for rec in print_records if print_ongoing(rec)),
        "printCompleted": sum(1 for rec in print_records if print_completed(rec)),
        "animeTotal": len(anime),
        "printTotal": len(print_records),
        "basis": "Current status plus airing/publication metadata; missing metadata falls back to current status.",
    }


def _activity_feed(events, limit=100):
    feed = []
    for event in events[:limit]:
        event_date = event["date"]
        feed.append({
            "date": event_date.isoformat() if hasattr(event_date, "isoformat") else str(event_date),
            "label": event["label"],
            "title": event["title"],
            "media": event["media"],
            "type": event["type"],
            "id": event["id"],
        })
    return feed


def _velocity_heatmap(events, now):
    today = now.date()
    start = today - timedelta(days=today.weekday(), weeks=11)
    day_counts = Counter(
        event["date"] for event in events
        if isinstance(event["date"], date) and start <= event["date"] <= today
    )
    weeks = []
    cursor = start
    for _ in range(12):
        cells = []
        for day_offset in range(7):
            day = cursor + timedelta(days=day_offset)
            cells.append(day_counts.get(day, 0))
        weeks.append({"label": cursor.strftime("%b %d"), "cells": cells})
        cursor += timedelta(days=7)

    active_dates = set(day_counts)
    streak = 0
    if day_counts.get(today, 0) > 0:
        cursor = today
        while day_counts.get(cursor, 0) > 0:
            streak += 1
            cursor -= timedelta(days=1)

    last_active = max(active_dates) if active_dates else None
    last_streak = 0
    if last_active:
        cursor = last_active
        while day_counts.get(cursor, 0) > 0:
            last_streak += 1
            cursor -= timedelta(days=1)

    longest = 0
    current_run = 0
    previous = None
    for day in sorted(active_dates):
        if previous is not None and (day - previous).days == 1:
            current_run += 1
        else:
            current_run = 1
        longest = max(longest, current_run)
        previous = day

    return {
        "weeks": weeks,
        "today": day_counts.get(today, 0),
        "streak": streak,
        "lastStreak": last_streak,
        "longestStreak": longest,
        "lastActive": last_active.isoformat() if last_active else None,
        "start": start.isoformat(),
        "end": today.isoformat(),
        "max": max((max(week["cells"]) for week in weeks), default=0),
    }


def _db_coverage(rows):
    def flag(rec, field):
        value = _get(rec, field, None)
        if isinstance(value, str):
            return bool(value.strip())
        return bool(value)

    def has_id(rec, field):
        value = _get(rec, field, None)
        return bool(value) and str(value).strip() not in ("", "0", "None")

    def has_text(rec, field):
        return bool(str(_get(rec, field, "") or "").strip())

    def has_genres(rec):
        return bool(_record_tags(rec, "genres"))

    def has_total(rec):
        return _record_total(rec) > 0

    specs = (
        ("Poster / cover", lambda rec: flag(rec, "poster_present") or has_text(rec, "cover_url")
         or has_text(rec, "cover_path") or has_text(rec, "poster_url") or has_text(rec, "poster_path")),
        ("Synopsis", lambda rec: flag(rec, "description_present") or has_text(rec, "synopsis")),
        ("Genres", has_genres),
        ("Release date", lambda rec: flag(rec, "release_date") or _as_int(_get(rec, "year"), 0) > 0),
        ("Progress total", has_total),
        ("AniList ID", lambda rec: has_id(rec, "anilist_id")),
        ("MAL ID", lambda rec: has_id(rec, "mal_id")),
        ("Kitsu / MangaDex ID", lambda rec: has_id(rec, "kitsu_id")),
    )
    colors = ("#10b981", "#06b6d4", "#8b5cf6", "#f59e0b", "#3b82f6", "#ec4899", "#f43f5e", "#14b8a6")
    total = len(rows)
    return [
        {"label": label, "count": sum(1 for rec in rows if predicate(rec)),
         "percent": round(sum(1 for rec in rows if predicate(rec)) * 100 / total, 1) if total else 0,
         "color": color}
        for (label, predicate), color in zip(specs, colors)
    ]


def _roi_titles(rows):
    result = []
    for rec in rows:
        tier = _tier_key(rec)
        total = _record_total(rec)
        if not tier or total <= 0:
            continue
        result.append({
            "title": str(_get(rec, "title", "") or ""),
            "units": total,
            "tierNum": TIER_NUMBERS[tier],
            "tier": tier,
            "media": MEDIA_LABELS.get(_media_type(rec), _media_type(rec).title()),
            "watched": _record_progress(rec),
        })
    result.sort(key=lambda item: (-item["units"], -item["tierNum"], item["title"].casefold()))
    return result[:28]


def _genre_cooccurrence(rows):
    pairs = {}
    for rec in rows:
        genres = list(dict.fromkeys(_record_tags(rec, "genres")))
        for first_index in range(len(genres)):
            for second_index in range(first_index + 1, len(genres)):
                first, second = genres[first_index], genres[second_index]
                key = tuple(sorted((first.casefold(), second.casefold())))
                entry = pairs.setdefault(key, {"source": first, "target": second, "weight": 0})
                entry["weight"] += 1
    return sorted(pairs.values(), key=lambda item: (-item["weight"], item["source"].casefold(), item["target"].casefold()))[:60]


def _decade_breakdown(rows):
    decades = {}
    for rec in rows:
        year = _as_int(_get(rec, "year"), 0)
        if year < 1980 or year > 2029:
            continue
        decade = f"{(year // 10) * 10}s"
        entry = decades.setdefault(decade, {"decade": decade, "anime": 0, "manga": 0, "manhwa": 0, "manhua": 0})
        media = _media_type(rec)
        if media in entry:
            entry[media] += 1
    order = ["1980s", "1990s", "2000s", "2010s", "2020s"]
    keys = [key for key in order if key in decades] + sorted(key for key in decades if key not in order)
    return [{**decades[key], "total": sum(decades[key][media] for media in ("anime", "manga", "manhwa", "manhua"))}
            for key in keys]


def _dna_profile(rows):
    total = len(rows)
    if total == 0:
        return {"scores": [], "archetype": "EMPTY VAULT", "note": "No records match the current filters."}
    active = [rec for rec in rows if _status_key(rec) == "active"]
    completed = [rec for rec in rows if _status_key(rec) == "done"]
    active_units = [_record_progress(rec) for rec in active if _record_total(rec) > 0]
    binge = min(100, round(sum(active_units) / len(active_units))) if active_units else 0
    known = [min(_record_progress(rec), _record_total(rec)) / _record_total(rec)
             for rec in rows if _record_total(rec) > 0]
    completion = round(sum(known) / len(known) * 100, 1) if known else 0
    modern = sum(1 for rec in rows if _as_int(_get(rec, "year"), 0) >= 2015) / total * 100
    rewatch_values = [_as_int(_get(rec, "rewatches", 0)) for rec in completed]
    loyalty = min(100, round(sum(rewatch_values) / len(rewatch_values) * 33.333)) if rewatch_values else 0
    tiered = [rec for rec in rows if _tier_key(rec)]
    strict = (sum(1 for rec in tiered if _tier_key(rec) in {"SSS", "SS", "S"}) / len(tiered) * 100
              if tiered else 0)
    print_share = sum(1 for rec in rows if _media_type(rec) in PRINT_MEDIA) / total * 100
    scores = [
        {"key": "binge", "label": "Binge Stamina", "value": binge},
        {"key": "completion", "label": "Completion", "value": completion},
        {"key": "modern", "label": "Modern Era", "value": round(modern, 1)},
        {"key": "loyalty", "label": "Rewatch Loyalty", "value": loyalty},
        {"key": "strictness", "label": "Tier Strictness", "value": round(strict, 1)},
        {"key": "print", "label": "Print Affinity", "value": round(print_share, 1)},
    ]
    archetype = "MARATHON TITAN" if binge >= 70 else (
        "WEBTOON SAGE" if print_share >= 50 and modern >= 50 else "VAULT CURATOR"
    )
    return {"scores": scores, "archetype": archetype,
            "note": "Derived from the filtered collection; not a measured score."}


def _burndown(rows):
    planned = [rec for rec in rows if _status_key(rec) == "planned"]
    backlog = len(planned)
    units = sum(_record_total(rec) for rec in planned if _record_total(rec) > 0)
    basis = "sum of planned episode/chapter totals"
    if units <= 0 and backlog:
        units = backlog
        basis = "planned titles (no totals available; 1 unit each)"
    pace = 15
    days = (units + pace - 1) // pace if units else 0
    projection = []
    for index in range(9):
        day = round(days * index / 8, 2)
        projection.append({"day": day, "remaining": max(0, units - pace * day)})
    return {"backlog": backlog, "units": units, "defaultPace": pace, "daysAtDefault": days,
            "basis": basis, "projection": projection}


def _watch_hours(rows):
    total = 0.0
    tracked = 0
    for rec in rows:
        if _media_type(rec) != "anime":
            continue
        duration = _as_int(_get(rec, "duration", 0))
        if duration <= 0:
            continue
        total_records = _record_total(rec)
        watched = min(_record_progress(rec), total_records) if total_records > 0 else _record_progress(rec)
        total += watched * duration / 60.0
        tracked += 1
    return {"hours": round(total, 1) if tracked else None, "tracked": tracked,
            "basis": "Anime episodes × stored duration (minutes); print reading time is not tracked."}



def build_dashboard(records, filters=None, now=None) -> dict:
    now = now or datetime.now()
    f = filters or {}
    allrec = list(records)
    days = DATE_WINDOWS.get(f.get("dates", "all"))
    cutoff = now.date() - timedelta(days=days - 1) if days else None
    activity_type = f.get("activity_type", "all")
    rows = [r for r in allrec if _keep(r, f, now)]

    statuses = Counter(norm_status(_get(r, "status")) for r in rows)
    media = Counter(norm_media(_get(r, "media_type")) for r in rows)
    genre_n, genre_media = Counter(), defaultdict(Counter)
    for r in rows:
        for g in dict.fromkeys(_get(r, "genres", []) or []):
            genre_n[g] += 1
            genre_media[g][norm_media(_get(r, "media_type"))] += 1

    by_media = {m: {k: 0 for k, _ in STATUSES} for m in MEDIA}
    for r in rows:
        by_media[norm_media(_get(r, "media_type"))][norm_status(_get(r, "status"))] += 1

    tiers = Counter(str(_get(r, "tier", "")).strip().upper() for r in rows
                    if str(_get(r, "tier", "") or "").strip().upper() in TIER_ORDER)
    tier_list = [{"tier": t, "count": tiers[t]} for t in TIER_ORDER if tiers[t]]
    tier_list += [{"tier": t, "count": c} for t, c in sorted(tiers.items()) if t not in TIER_ORDER]

    events = []
    activity_record_indexes = set()
    activity_event_counts = Counter()
    for index, r in enumerate(rows):
        for key, label in DATE_FIELDS:
            d = parse_date(_get(r, key))
            event_type = {
                "first_date": "started",
                "last_date": "last_progress",
                "completed_date": "completed",
            }[key]
            if (
                d
                and d <= now.date()
                and (cutoff is None or d >= cutoff)
                and (activity_type == "all" or event_type == activity_type)
            ):
                media_type = norm_media(_get(r, "media_type"))
                events.append({
                    "date": d,
                    "label": label,
                    "type": event_type,
                    "title": str(_get(r, "title", "")),
                    "media": media_type,
                    "id": _get(r, "id", index),
                })
                activity_record_indexes.add(index)
                activity_event_counts[label] += 1
    events.sort(key=lambda event: event["date"], reverse=True)
    months = Counter(f"{event['date'].year}-{event['date'].month:02d}" for event in events)
    month_media = defaultdict(Counter)
    heat_counts = defaultdict(Counter)
    media_activity = Counter()
    completion_months = Counter()
    for event in events:
        event_date = event["date"]
        month_key = f"{event_date.year}-{event_date.month:02d}"
        month_media[month_key][event["media"]] += 1
        heat_counts[event_date.year][event_date.month] += 1
        media_activity[event["media"]] += 1
        if event["type"] == "completed":
            completion_months[month_key] += 1
    heat = {}
    if events:
        first_event = min(event["date"] for event in events)
        last_event = max(event["date"] for event in events)
        heat = {
            str(year): {str(month): heat_counts[year][month] for month in range(1, 13)}
            for year in range(first_event.year, last_event.year + 1)
        }
        first_month = date(first_event.year, first_event.month, 1)
        last_month = date(last_event.year, last_event.month, 1)
        cursor = first_month
        while cursor <= last_month:
            month_key = f"{cursor.year}-{cursor.month:02d}"
            months.setdefault(month_key, 0)
            month_media.setdefault(month_key, Counter())
            next_month = date(cursor.year + (cursor.month == 12), 1 if cursor.month == 12 else cursor.month + 1, 1)
            cursor = next_month

    anime = [r for r in rows if norm_media(_get(r, "media_type")) == "anime"]
    scores = []
    for r in anime:
        raw = _get(r, "score")
        try:
            value = float(raw)
            if raw not in (None, "") and value != 0 and 0 <= value <= 10:
                scores.append(value)
        except (TypeError, ValueError, OverflowError):
            continue
    years = Counter(int(_get(r, "year")) for r in rows if str(_get(r, "year", "")).isdigit())
    release_years = Counter(
        (norm_media(_get(record, "media_type")), int(_get(record, "year")))
        for record in rows
        if str(_get(record, "year", "")).isdigit()
    )

    active = [r for r in rows if norm_status(_get(r, "status")) == "active"]
    active.sort(key=lambda r: str(_get(r, "last_date", "")), reverse=True)
    completed = [r for r in rows if norm_status(_get(r, "status")) == "done"]
    anime = [r for r in rows if norm_media(_get(r, "media_type")) == "anime"]
    literature = [r for r in rows if norm_media(_get(r, "media_type")) in {"manga", "manhwa", "manhua"}]

    def missing_count(record, key, fallback=None):
        value = _get(record, key, fallback)
        if key == "genres":
            return not any(str(genre).strip() for genre in (value or []))
        return not bool(value)

    metadata_fields = {
        "poster": "poster_present",
        "description": "description_present",
        "genres": "genres",
        "releaseDate": "release_date",
        "progressTotal": "total",
    }
    metadata = {}
    for metric, field in metadata_fields.items():
        missing_by_media = {
            media_type: sum(
                missing_count(record, field)
                for record in rows
                if norm_media(_get(record, "media_type")) == media_type
            )
            for media_type in MEDIA
        }
        metadata[metric] = {
            "missing": sum(missing_by_media.values()),
            "byMedia": missing_by_media,
        }

    progress_known = []
    for record in rows:
        try:
            total = int(_get(record, "total"))
            progress = max(0, int(_get(record, "progress", 0) or 0))
        except (TypeError, ValueError, OverflowError):
            continue
        if total > 0:
            progress_known.append((progress, total))
    avg_progress = (
        round(sum(min(progress, total) * 100 / total for progress, total in progress_known) / len(progress_known), 1)
        if progress_known else None
    )
    rating_distribution = Counter()
    for record in anime:
        raw_score = _get(record, "score")
        try:
            score = float(raw_score)
        except (TypeError, ValueError, OverflowError):
            continue
        if raw_score not in (None, "") and score != 0 and 0 <= score <= 10:
            rating_distribution[str(score)] += 1
    category_totals = {media_type: media[media_type] for media_type in MEDIA[:-1]}

    def opts(values):
        return [{"value": v, "label": v.title() if v.islower() else v} for v in values]

    radial = _radial_data(rows, allrec, f, now)
    velocity = _velocity_heatmap(events, now)
    burndown = _burndown(rows)
    return {
        "updatedAt": now.isoformat(timespec="seconds"),
        "allCount": len(allrec),
        "kpis": {
            "total": len(rows), "completed": statuses["done"], "inProgress": statuses["active"],
            "favorites": sum(1 for r in rows if _get(r, "favorite", False)),
            "avgScore": round(sum(scores) / len(scores), 2) if scores else None,
            "ratedCount": len(scores),
            "episodes": [_sum_field(anime, "progress"), _sum_field(anime, "total")],
            "chapters": [_sum_field(literature, "progress"), _sum_field(literature, "total")],
            "tiered": sum(tiers.values()), "uniqueGenres": len(genre_n),
            "categoryTotals": category_totals,
            "progressPercent": avg_progress,
            "ongoingItems": len(active),
            "finishedItems": len(completed),
        },
        "media": [
            {"label": m.title(), "key": m, "count": media[m]}
            for m in MEDIA
            if media[m]
        ],
        "formats": [
            {"key": k, "value": k, "label": k, "count": v}
            for k, v in sorted(Counter(_fmt(r) for r in rows).items())
        ],
        "genres": [{"label": g, "count": c, "media": genre_media[g].most_common(1)[0][0]}
                   for g, c in genre_n.most_common(24)],
        "genrePercentages": [
            {"label": genre, "count": count, "percent": round(count * 100 / len(rows), 1) if rows else 0}
            for genre, count in genre_n.most_common(24)
        ],
        "status": [{"key": k, "label": lbl, "count": statuses[k]} for k, lbl in STATUSES],
        "statusByMedia": by_media,
        "tiers": tier_list,
        "months": [{"ym": k, "count": months[k]} for k in sorted(months)],
        "monthsByMedia": [
            {"ym": month, **{media_type: month_media[month][media_type] for media_type in MEDIA[:-1]}}
            for month in sorted(months)
        ],
        "heat": dict(sorted(heat.items())),
        "heatScale": {"min": 0, "max": max((count for values in heat.values() for count in values.values()), default=0)},
        "activityByMedia": [
            {"key": media_type, "label": media_type.title(), "count": media_activity[media_type]}
            for media_type in MEDIA[:-1]
        ],
        "completionTrends": [{"ym": month, "count": completion_months[month]} for month in sorted(months)],
        "releaseYears": [
            {"media": media_type, "year": year, "count": count}
            for (media_type, year), count in sorted(release_years.items())
        ],
        "metadataCompleteness": metadata,
        "ratingDistribution": [
            {"score": score, "count": count}
            for score, count in sorted(rating_distribution.items(), key=lambda pair: float(pair[0]))
        ],
        "favoriteTitles": [
            {
                "id": _get(record, "id"),
                "title": str(_get(record, "title", "") or ""),
                "media": norm_media(_get(record, "media_type")),
            }
            for record in sorted(
                (record for record in rows if _get(record, "favorite", False)),
                key=lambda record: str(_get(record, "title", "")).casefold(),
            )[:8]
        ],
        "personalActivity": {
            "recordedItems": len(activity_record_indexes),
            "recordedEvents": len(events),
            "starts": activity_event_counts["Started"],
            "lastProgressDates": activity_event_counts["Last progress"],
            "completionDates": activity_event_counts["Completed"],
            "activeItems": len(active),
            "startedTitles": len({event["id"] for event in events if event["type"] == "started"}),
            "completedTitles": len({event["id"] for event in events if event["type"] == "completed"}),
            "currentlyWatching": sum(norm_media(_get(record, "media_type")) == "anime" for record in active),
            "currentlyReading": sum(norm_media(_get(record, "media_type")) != "anime" for record in active),
            "recordedProgressUpdates": activity_event_counts["Last progress"],
            "episodesWatched": _sum_field(anime, "progress"),
            "chaptersRead": _sum_field(literature, "progress"),
            "dateWindow": f.get("dates", "all"),
            "activityType": activity_type,
        },
        "years": [{"year": y, "count": years[y]} for y in sorted(years)],
        "inProgress": [{"id": _get(r, "id"), "title": str(_get(r, "title", "")),
                        "media": norm_media(_get(r, "media_type")),
                        "progress": int(_get(r, "progress", 0) or 0),
                        "total": int(_get(r, "total", 0) or 0)} for r in active[:8]],
        "activity": [
            {
                "date": event["date"].isoformat(),
                "label": event["label"],
                "title": event["title"],
                "media": event["media"],
                "type": event["type"],
                "id": event["id"],
            }
            for event in events[:8]
        ],
        "watchHours": _watch_hours(rows),
        "mediaCounts": _media_counts(allrec),
        "statusCounts": _status_counts(rows),
        "tiersAll": _tiers_all(rows),
        "studios": _studio_rows(rows),
        "seasons": _season_rows(rows),
        "progressBuckets": _progress_buckets(rows),
        "marathons": _marathon_rows(rows),
        "origins": _origin_rows(rows),
        "sourceProviders": _source_rows(rows),
        "rewatches": _rewatch_rows(rows),
        "runtimes": _runtime_rows(rows),
        "lifecycle": _lifecycle_rows(rows),
        "velocityHeatmap": velocity,
        "activitySpark": {
            "labels": [week["label"] for week in velocity["weeks"]],
            "values": [sum(week["cells"]) for week in velocity["weeks"]],
        },
        "activityFeed": _activity_feed(events),
        "dbCoverage": _db_coverage(rows),
        "roiTitles": _roi_titles(rows),
        "genreCooccurrence": _genre_cooccurrence(rows),
        "genreTier": _genre_tier(rows),
        "decadeBreakdown": _decade_breakdown(rows),
        "decadeExcluded": sum(1 for rec in rows if not (1980 <= _as_int(_get(rec, "year"), 0) <= 2029)),
        "dna": _dna_profile(rows),
        "burndown": burndown,
        "burnbacklog": burndown["backlog"],
        "totalAll": len(allrec),
        "query": f.get("query", ""),
        "radial": radial,
        # filter options come from ALL records so choosing one never empties the lists
        "options": {
            "media": opts([m for m in MEDIA if any(norm_media(_get(r, "media_type")) == m for r in allrec)]),
            "status": [{"value": k, "label": lbl} for k, lbl in STATUSES
                       if k != "unknown" or any(norm_status(_get(r, "status")) == k for r in allrec)],
            "format": opts(sorted({_fmt(r) for r in allrec})),
            "genre": opts(sorted({g for r in allrec for g in (_get(r, "genres", []) or [])})),
            "year": opts(sorted({str(_get(r, "year")) for r in allrec if str(_get(r, "year", "")).isdigit()})),
            "activityType": opts(["started", "last_progress", "completed"]),
        },
    }
