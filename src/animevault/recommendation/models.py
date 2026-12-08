from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class RecommendationCandidate:
    title: str
    media_type: str = "TV"
    genres: tuple[str, ...] = ()
    studios: tuple[str, ...] = ()
    synopsis: str = ""
    mal_id: int | None = None
    title_en: str | None = None
    title_ja: str | None = None
    score: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["genres"] = list(self.genres or ())
        data["studios"] = list(self.studios or ())
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "RecommendationCandidate":
        data = dict(data)
        data["genres"] = tuple(data.get("genres") or ())
        data["studios"] = tuple(data.get("studios") or ())
        return cls(**data)


@dataclass
class RecommendationResult:
    title: str
    media_type: str = "TV"
    genres: tuple[str, ...] = ()
    score_breakdown: dict[str, float] = field(default_factory=dict)
    is_cached: bool = False
    score: float = 0.0
