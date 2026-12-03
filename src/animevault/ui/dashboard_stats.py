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
    "activity_event", "ranking",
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
