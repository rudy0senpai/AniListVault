from __future__ import annotations

import json
from pathlib import Path
from typing import Any


class FeedbackStore:
    def __init__(self, path):
        self.path = Path(path)
        self._records: list[dict[str, Any]] = self._read_file()

    def _read_file(self) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            return data if isinstance(data, list) else []
        except Exception:
            return []

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(self._records, ensure_ascii=False),
            encoding="utf-8",
        )

    def record(self, action: str, candidate_key: str, title: str = "") -> None:
        weight = 0.1 if str(action).lower() == "like" else -0.1
        self._records.append(
            {
                "action": action,
                "candidate_key": candidate_key,
                "title": title,
                "weight": weight,
            }
        )
        self._save()

    def read(self) -> list[dict[str, Any]]:
        return list(self._records)

    def preference_adjustments(self) -> dict[str, float]:
        adjustments: dict[str, float] = {}
        for record in self._records:
            key = str(record.get("candidate_key", ""))
            adjustments[key] = adjustments.get(key, 0.0) + float(
                record.get("weight", 0.0)
            )
        return {
            key: max(-0.5, min(0.5, value))
            for key, value in adjustments.items()
        }
