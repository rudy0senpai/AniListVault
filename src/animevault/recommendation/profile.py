from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


def media_type_of(item: Any) -> str:
    """Return a coarse media namespace: anime, manga, manhwa or manhua."""
    category = getattr(item, "category", None)
    if category:
        return str(category).lower()
    media_type = str(getattr(item, "media_type", "") or "").lower()
    if media_type in ("", "tv", "anime", "oav", "movie"):
        return "anime"
    if media_type in ("manga", "manhwa", "manhua"):
        return media_type
    return media_type or "anime"


def _genres(value: Any) -> tuple[str, ...]:
    if value is None:
        return ()
    if isinstance(value, str):
        return (value.lower(),)
    try:
        return tuple(str(genre).lower() for genre in value if genre)
    except TypeError:
        return (str(value).lower(),)


@dataclass
class Seed:
    id: int | None
    title: str
    media_type: str
    mal_id: int | None
    genres: tuple[str, ...] = ()
    favorite: bool = False
    score: float = 0.0
    status: str = ""


@dataclass
class UserProfile:
    positive_genres: dict[str, float] = field(default_factory=dict)
    negative_genres: dict[str, float] = field(default_factory=dict)
    positive_seeds: list[Seed] = field(default_factory=list)
    negative_seeds: list[Seed] = field(default_factory=list)


def _seed_from_item(item: Any) -> Seed:
    return Seed(
        id=getattr(item, "id", None),
        title=str(getattr(item, "title", "") or ""),
        media_type=media_type_of(item),
        mal_id=getattr(item, "mal_id", None),
        genres=_genres(getattr(item, "genres", None)),
        favorite=bool(getattr(item, "favorite", False)),
        score=float(getattr(item, "score", 0) or 0),
        status=str(getattr(item, "status", "") or "").lower(),
    )


def build_profile(items) -> UserProfile:
    seeds = [_seed_from_item(item) for item in items]

    groups: dict[tuple, list[Seed]] = {}
    for seed in seeds:
        if seed.mal_id is not None:
            key = (seed.mal_id, seed.media_type)
        else:
            key = (seed.id, seed.media_type, seed.title)
        groups.setdefault(key, []).append(seed)

    unique: list[Seed] = []
    for group in groups.values():
        if len(group) == 1:
            unique.append(group[0])
        else:
            group.sort(
                key=lambda seed: (
                    seed.favorite,
                    seed.score,
                    seed.status != "dropped",
                ),
                reverse=True,
            )
            unique.append(group[0])

    profile = UserProfile()
    for seed in unique:
        if seed.status == "plan_to_watch":
            continue
        if seed.favorite:
            profile.positive_seeds.append(seed)
            for genre in seed.genres:
                profile.positive_genres.setdefault(genre, 1.0)
        elif seed.status == "dropped":
            profile.negative_seeds.append(seed)
            for genre in seed.genres:
                profile.negative_genres.setdefault(genre, 1.0)
    return profile
