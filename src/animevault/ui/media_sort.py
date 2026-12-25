"""Sorting helpers for AnimeVault library items."""

from __future__ import annotations

from animevault.tiers import tier_sort_key


def _progress_ratio(item) -> float | None:
    total = getattr(item, "episodes", None) or getattr(item, "chapters", 0)
    watched = getattr(item, "episodes_watched", None)
    if watched is None:
        watched = getattr(item, "chapters_read", 0)
    return min(watched or 0, total) / total if total else None


def _total_count(item) -> int:
    total = getattr(item, "episodes", None)
    if total is None:
        total = getattr(item, "chapters", 0)
    return total or 0


def sort_media_items(items: list, mode: str) -> list:
    """Return a sorted copy of *items* according to the given sort *mode*."""
    if mode == "tier":
        return sorted(items, key=lambda i: (tier_sort_key(i.tier), i.title.casefold()))
    if mode == "title_desc":
        return sorted(items, key=lambda i: i.title.casefold(), reverse=True)
    if mode == "added":
        return sorted(items, key=lambda i: -(i.id or 0))
    if mode == "updated":
        return sorted(items, key=lambda i: (i.metadata_fetched_at or ""), reverse=True)
    if mode == "year":
        return sorted(
            items,
            key=lambda i: (-(getattr(i, "season_year", None) or 0), i.title.casefold()),
        )
    if mode == "progress":
        return sorted(
            items,
            key=lambda i: (
                (r := _progress_ratio(i)) is None,
                -(r or 0),
                i.title.casefold(),
            ),
        )
    if mode == "progress_asc":
        return sorted(
            items,
            key=lambda i: (
                (r := _progress_ratio(i)) is None,
                r or 0,
                i.title.casefold(),
            ),
        )
    if mode == "episodes":
        return sorted(items, key=lambda i: (-_total_count(i), i.title.casefold()))
    if mode == "episodes_asc":
        return sorted(items, key=lambda i: (_total_count(i), i.title.casefold()))
    if mode == "recent_activity":
        return sorted(
            items,
            key=lambda item: max(
                str(getattr(item, field, "") or "")
                for field in (
                    "first_watched",
                    "last_watched",
                    "completed_date",
                    "first_read",
                    "last_read",
                )
            ),
            reverse=True,
        )
    if mode in {"score_desc", "score_asc"}:
        reverse = mode == "score_desc"
        return sorted(
            items,
            key=lambda item: (
                getattr(item, "score", None) in (None, 0),
                -(getattr(item, "score", 0) or 0) if reverse else (getattr(item, "score", 0) or 0),
                item.title.casefold(),
            ),
        )
    return sorted(items, key=lambda i: i.title.casefold())
