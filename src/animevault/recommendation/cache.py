from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Iterable

from .models import RecommendationCandidate


class CatalogueCache:
    def __init__(self, path, ttl_seconds: int = 300):
        self.path = Path(path)
        self.ttl_seconds = ttl_seconds

    def write(self, items: Iterable[RecommendationCandidate]) -> None:
        payload = {
            "saved_at": time.time(),
            "items": [item.to_dict() for item in items],
        }
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(payload, ensure_ascii=False),
            encoding="utf-8",
        )

    def read(self, allow_stale: bool = True):
        if not self.path.exists():
            return [], False
        try:
            payload = json.loads(self.path.read_text(encoding="utf-8"))
            items = [
                RecommendationCandidate.from_dict(item)
                for item in payload.get("items", [])
            ]
            saved_at = float(payload.get("saved_at", 0))
        except Exception:
            return [], False
        age = max(0.0, time.time() - saved_at)
        stale = age >= self.ttl_seconds
        if stale and not allow_stale:
            return [], False
        return items, stale
