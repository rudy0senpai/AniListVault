from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Iterable

from .models import RecommendationCandidate


class SparseContentRetriever:
    def __init__(self, cache_dir=None):
        self.cache_dir = Path(cache_dir) if cache_dir is not None else None
        self.cache_hit = False
        self._candidates: list[RecommendationCandidate] = []
        self._signature = ""

    def fit(self, candidates: Iterable[RecommendationCandidate]):
        candidates = list(candidates)
        signature = hashlib.sha256(
            json.dumps(
                [candidate.to_dict() for candidate in candidates],
                sort_keys=True,
                default=str,
            ).encode("utf-8")
        ).hexdigest()

        if self.cache_dir is not None:
            self.cache_dir.mkdir(parents=True, exist_ok=True)
            cache_file = self.cache_dir / "features.json"
            if cache_file.exists():
                try:
                    payload = json.loads(cache_file.read_text(encoding="utf-8"))
                    if payload.get("signature") == signature:
                        self.cache_hit = True
                        self._candidates = [
                            RecommendationCandidate.from_dict(item)
                            for item in payload.get("candidates", [])
                        ]
                        self._signature = signature
                        return self
                except Exception:
                    pass
            self.cache_hit = False
            cache_file.write_text(
                json.dumps(
                    {"signature": signature, "candidates": [c.to_dict() for c in candidates]},
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
        else:
            self.cache_hit = False

        self._candidates = candidates
        self._signature = signature
        return self

    def retrieve(self, profile, limit: int = 10):
        positive = set(profile.positive_genres)
        scored = []
        for candidate in self._candidates:
            score = sum(
                1 for genre in candidate.genres if str(genre).lower() in positive
            )
            scored.append((candidate, float(score)))
        scored.sort(key=lambda pair: (-pair[1], pair[0].title))
        return scored[:limit]
